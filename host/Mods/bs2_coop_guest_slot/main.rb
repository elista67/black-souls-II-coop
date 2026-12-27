# encoding: UTF-8
# Disposable co-op test: runtime-only guest actor based on local party leader.
# Does not change the game archive. Saving is disabled after a guest is added.
module BS2CoopGuestSlot
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  @guest_id=nil
  @ever_spawned=false
  def self.guest_id; @guest_id; end
  def self.saving_blocked?; @ever_spawned; end
  def self.log(*values)
    File.open(File.join(ROOT,'guest-slot.log'),'ab') {|f| f.puts(values.join(' '))}
  rescue StandardError
    nil
  end
  def self.peer_ready?
    p=File.join(IPC,'peers.tsv')
    return false if Time.now-File.mtime(p)>2
    raw=File.open(p,'rb'){|f| f.read(4097)}
    return false unless raw && raw.bytesize<=4096 && raw[-1,1]=="\n"
    rows=raw.split("\n")
    h=rows.shift.to_s.split("\t")
    h[0]=='BS2COOP1' && h[1]=='online' && h[2]=='1' && rows.any?{|line|line.split("\t")[0]=='2'}
  rescue IOError,SystemCallError
    false
  end
  def self.spawn_guest
    return if @ever_spawned || !peer_ready? || !$game_party || !$game_actors || !$data_actors
    return if $game_map.interpreter.running? || $game_message.busy? || $game_player.transfer?
    leader=$game_party.leader
    return unless leader && $game_party.battle_members.size < $game_party.max_battle_members
    profile=defined?(BS2CoopAvatar) ? BS2CoopAvatar.profiles[2] : nil
    unless profile
      log('WAIT_GUEST_PROFILE')
      return
    end
    if defined?(BS2CoopGuestCharacter) && !BS2CoopGuestCharacter.initial_state
      log('WAIT_GUEST_CHARACTER')
      return
    end
    base=$data_actors[profile[:actor]]
    return unless $data_classes[profile[:class_id]]
    return unless base
    id=$data_actors.length
    return if id<1 || id>999999 || $data_actors[id]
    # Local actor data only; the copy stays exclusively in memory.
    copy=Marshal.load(Marshal.dump(base))
    copy.id=id
    copy.name=profile[:name].empty? ? 'Co-op Guest' : profile[:name]
    copy.nickname='Guest'
    copy.class_id=profile[:class_id]
    copy.initial_level=[[profile[:level],1].max,copy.max_level].min
    @ever_spawned=true
    $data_actors[id]=copy
    guest=$game_actors[id]
    raise 'Guest instantiation failed' unless guest && guest.id==id
    if defined?(BS2CoopGuestCharacter)
      raise 'Guest character initialization failed' unless BS2CoopGuestCharacter.apply_initial(guest,profile)
    end
    $game_party.add_actor(id)
    raise 'Guest not in battle party' unless $game_party.battle_members.any?{|a| a.id==id}
    @guest_id=id
    log('GUEST_READY','host',leader.id,'guest',id,'template',profile[:actor],'class',profile[:class_id],'party',$game_party.battle_members.map{|a|a.id}.join(','))
  rescue StandardError => e
    begin
      $game_party.remove_actor(id) if id && $game_party
      $data_actors[id]=nil if id && $data_actors
    rescue StandardError
    end
    @guest_id=nil
    log('GUEST_FAILED',e.class,e.message)
  end
end

if defined?(Scene_Map) && Scene_Map.method_defined?(:update)
  class Scene_Map
    alias_method :bs2_guest_slot_orig_update,:update
    def update(*args,&block)
      result=bs2_guest_slot_orig_update(*args,&block)
      begin
        BS2CoopGuestSlot.spawn_guest if Input.trigger?(:F7)
      rescue StandardError => e
        BS2CoopGuestSlot.log('INPUT_ERROR',e.class)
      end
      result
    end
  end
end
if defined?(DataManager)
  singleton=class << DataManager;self;end
  if DataManager.respond_to?(:save_game)
    singleton.class_eval do
      alias_method :bs2_guest_slot_orig_save,:save_game
      def save_game(*args,&block)
        if BS2CoopGuestSlot.saving_blocked?
          BS2CoopGuestSlot.log('SAVE_BLOCKED runtime guest')
          return false
        end
        bs2_guest_slot_orig_save(*args,&block)
      end
    end
  end
  if DataManager.respond_to?(:save_game_without_rescue)
    singleton.class_eval do
      alias_method :bs2_guest_slot_orig_save_direct,:save_game_without_rescue
      def save_game_without_rescue(*args,&block)
        if BS2CoopGuestSlot.saving_blocked?
          BS2CoopGuestSlot.log('SAVE_BLOCKED runtime guest')
          return false
        end
        bs2_guest_slot_orig_save_direct(*args,&block)
      end
    end
  end
end
BS2CoopGuestSlot.log('HOOK installed')

