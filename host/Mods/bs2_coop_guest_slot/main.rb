# encoding: UTF-8
# Disposable co-op test: runtime-only guest actor based on local party leader.
# Does not change the game archive. Saving is disabled after a guest is added.
module BS2CoopGuestSlot
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  @guest_id=nil
  @ever_spawned=false
  @battle_active=false;@participating=false;@origin=nil;@escaped_wait=false;@escape_ratio=nil;@host_left=false;@host_escape_ratio=nil
  JOIN_DISTANCE=5
  def self.guest_id; @guest_id; end
  def self.saving_blocked?; @ever_spawned; end
  def self.battle_active?; @battle_active; end
  def self.participating?; @participating; end
  def self.host_left?; @host_left; end
  def self.origin; @origin; end
  def self.participant_id; @participating ? (@guest_id || 0) : 0; end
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
  def self.peer_position
    p=File.join(IPC,'peers.tsv')
    return nil if Time.now-File.mtime(p)>2
    raw=File.open(p,'rb'){|f|f.read(4097)}
    return nil unless raw && raw.bytesize<=4096 && raw[-1,1]=="\n"
    lines=raw.split("\n");h=lines.shift.to_s.split("\t")
    return nil unless h[0]=='BS2COOP1' && h[1]=='online' && h[2]=='1'
    row=lines.find{|line|line.split("\t")[0]=='2'}.to_s.split("\t")
    return nil unless row.length==6 && row.all?{|v|v=~/\A[0-9]{1,16}\z/}
    [row[1].to_i,row[2].to_i,row[3].to_i]
  rescue IOError,SystemCallError
    nil
  end
  def self.near_peer?(origin=nil)
    return false if defined?(BS2CoopSolo) && BS2CoopSolo.host_locked?
    origin ||= [$game_map.map_id,$game_player.x,$game_player.y] if $game_map && $game_player
    peer=peer_position
    !!(origin && peer && peer[0]==origin[0] && (peer[1]-origin[1]).abs+(peer[2]-origin[2]).abs<=JOIN_DISTANCE)
  end
  def self.spawn_guest(allow_battle=false)
    return if @guest_id || !peer_ready? || !$game_party || !$game_actors || !$data_actors
    return unless defined?(BS2Progress) && BS2Progress.class_ready?
    return if !allow_battle && ($game_map.interpreter.running? || $game_message.busy? || $game_player.transfer?)
    return if defined?(BS2CoopGuestInventory) && !BS2CoopGuestInventory.ready?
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
    $data_actors[id]=copy
    guest=$game_actors[id]
    raise 'Guest instantiation failed' unless guest && guest.id==id
    if defined?(BS2CoopGuestCharacter)
      raise 'Guest character initialization failed' unless BS2CoopGuestCharacter.apply_initial(guest,profile)
    end
    $game_party.add_actor(id)
    raise 'Guest not in party' unless $game_party.all_members.any?{|a| a.id==id}
    @guest_id=id;@ever_spawned=true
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
  def self.prepare_guest_encounter(map,x,y,event_id)
    @queued_origin=[map,x,y,event_id,Time.now]
  end
  def self.host_near_origin?
    !!(@origin && $game_map && $game_map.map_id==@origin[0] && ($game_player.x-@origin[1]).abs+($game_player.y-@origin[2]).abs<=JOIN_DISTANCE)
  end
  def self.begin_proximity_battle
    return if @battle_active
    @origin=[$game_map.map_id,$game_player.x,$game_player.y]
    q=@queued_origin;@queued_origin=nil
    remote=q && q[0]==$game_map.map_id && Time.now-q[4]<5 && $game_map.interpreter.instance_variable_get(:@event_id)==q[3]
    @origin=q[0,3] if remote
    @battle_active=true;@participating=false;@escaped_wait=false;@escape_ratio=nil;@host_left=false;@host_escape_ratio=nil
    spawn_guest(true) unless @guest_id
    @participating=!!(@guest_id && near_peer?(@origin))
    @host_escaped_wait=false
    @host_left=!!(remote && @participating && !host_near_origin?)
    log('REMOTE_GUEST_SOLO',@origin.join(',')) if @host_left
    log('BATTLE_PARTICIPATION_START',@origin.join(','),@participating,guest_id)
  rescue StandardError=>e
    log('BATTLE_PARTICIPATION_ERROR',e.class,e.message)
    @battle_active=true;@participating=false
  end
  def self.finish_proximity_battle
    @battle_active=false;@participating=false;@origin=nil;@escaped_wait=false;@escape_ratio=nil;@host_left=false;@host_escape_ratio=nil
  end
  def self.capture_escape_ratio
    ratio=BattleManager.instance_variable_get(:@escape_ratio)
    @escape_ratio=ratio.to_f if ratio.is_a?(Numeric)
    @host_escape_ratio=ratio.to_f if ratio.is_a?(Numeric) && @host_escape_ratio.nil?
    @escape_preemptive=!!BattleManager.instance_variable_get(:@preemptive)
  end
  def self.escape_available?
    @battle_active && @participating && @guest_id && BattleManager.respond_to?(:can_escape?) && BattleManager.can_escape?
  end
  def self.try_host_escape(roll=nil)
    return :unavailable unless @battle_active && @participating && !@host_left && BattleManager.can_escape?
    capture_escape_ratio if @host_escape_ratio.nil?
    return :unavailable if @host_escape_ratio.nil?
    actors=$game_party.battle_members.reject{|a|a.id==@guest_id}
    return :unavailable unless actors.any?{|actor|actor.alive? && actor.hp>0}
    success=@escape_preemptive || (roll.nil? ? rand : roll)<@host_escape_ratio
    Sound.play_escape if defined?(Sound) && Sound.respond_to?(:play_escape)
    scene=defined?(SceneManager) ? SceneManager.scene : nil
    actors.each do |actor|
      actor.escape_failed_state_turn_count if !success && scene && actor.respond_to?(:escape_failed_state_turn_count)
      actor.escape_failed_reset_ap if scene && actor.respond_to?(:escape_failed_reset_ap)
      actor.ap=0 if actor.respond_to?(:ap=)
      actor.clear_actions
      actor.on_battle_end if success
    end
    if success
      @host_left=true;@host_escaped_wait=true
      BS2CoopHostAttack.host_left if defined?(BS2CoopHostAttack)
      log('HOST_ESCAPED_GUEST_CONTINUES',@guest_id)
      :left
    else
      @host_escape_ratio+=0.1;log('HOST_ESCAPE_FAILED');:failed
    end
  rescue StandardError=>e
    log('HOST_ESCAPE_ERROR',e.class,e.message);:unavailable
  end
  def self.try_host_join(scene=nil)
    return false unless @battle_active && @host_left && @participating && $game_party.in_battle
    if @host_escaped_wait
      @host_escaped_wait=false unless host_near_origin?
      return false
    end
    return false unless host_near_origin? && !$game_message.busy?
    return false if defined?(BS2CoopHostAttack) && BS2CoopHostAttack.waiting_for_guest?
    if scene
      ss=scene.instance_variable_get(:@spriteset)
      return false if ss && ss.respond_to?(:animation?) && ss.animation?
      subject=scene.instance_variable_get(:@subject)
      return false if subject && subject.respond_to?(:current_action) && subject.current_action && subject.current_action.item
    end
    actors=$game_party.all_members.reject{|a|a.id==@guest_id}
    return false if actors.empty?
    @host_left=false
    actors.each do |actor|
      actor.on_battle_start;actor.clear_actions if actor.respond_to?(:clear_actions)
      actor.make_start_ap(0) if actor.respond_to?(:make_start_ap)
    end
    BS2CoopHostAttack.host_joined if defined?(BS2CoopHostAttack)
    log('HOST_JOINED_ACTIVE_BATTLE',actors.map{|a|a.id}.join(','));true
  rescue StandardError=>e
    @host_left=true;log('HOST_JOIN_ERROR',e.class,e.message);false
  end
  def self.try_escape(actor,roll=nil)
    return :unavailable unless escape_available? && actor && actor.id==@guest_id && actor.alive?
    capture_escape_ratio if @escape_ratio.nil?
    return :unavailable if @escape_ratio.nil?
    # Use the engine's initialized escape probability, with separate failure bonus.
    success=@escape_preemptive || (roll.nil? ? rand : roll)<@escape_ratio
    Sound.play_escape if defined?(Sound) && Sound.respond_to?(:play_escape)
    scene=defined?(SceneManager) ? SceneManager.scene : nil
    actor.escape_failed_state_turn_count if !success && scene && actor.respond_to?(:escape_failed_state_turn_count)
    actor.escape_failed_reset_ap if scene && actor.respond_to?(:escape_failed_reset_ap)
    actor.ap=0 if actor.respond_to?(:ap=)
    actor.clear_actions
    if success
      actor.on_battle_end
      @participating=false;@escaped_wait=true
      log('GUEST_ESCAPED',actor.id)
      :left
    else
      @escape_ratio+=0.1
      log('GUEST_ESCAPE_FAILED',actor.id)
      :failed
    end
  rescue StandardError=>e
    log('GUEST_ESCAPE_ERROR',e.class,e.message);:unavailable
  end
  def self.try_join(scene=nil)
    return false unless @battle_active && !@participating && $game_party.in_battle
    if @escaped_wait
      @escaped_wait=false unless near_peer?(@origin)
      return false
    end
    return false unless near_peer?(@origin)
    return false if $game_message.busy?
    if scene
      return false if [:@enemy_window,:@actor_window,:@skill_window,:@item_window].any?{|v|w=scene.instance_variable_get(v);w && w.active}
      ss=scene.instance_variable_get(:@spriteset)
      return false if ss && ss.respond_to?(:animation?) && ss.animation?
      subject=scene.instance_variable_get(:@subject)
      return false if subject && subject.respond_to?(:current_action) && subject.current_action && subject.current_action.item
    end
    spawn_guest(true) unless @guest_id
    actor=@guest_id && $game_actors[@guest_id]
    return false unless actor && $game_party.all_members.include?(actor) && $game_party.battle_members.size<$game_party.max_battle_members
    @participating=true
    actor.on_battle_start
    actor.clear_actions if actor.respond_to?(:clear_actions)
    actor.make_start_ap(0) if actor.respond_to?(:make_start_ap)
    raise 'guest late join did not enter battle roster' unless $game_party.battle_members.include?(actor)
    if scene
      w=scene.instance_variable_get(:@status_window);w.refresh if w && w.respond_to?(:refresh)
      w=scene.instance_variable_get(:@actor_window);w.refresh if w && w.respond_to?(:refresh)
    end
    BS2CoopHostAttack.participant_joined(actor.id) if defined?(BS2CoopHostAttack)
    log('GUEST_JOINED_ACTIVE_BATTLE',actor.id,@origin.join(','))
    true
  rescue StandardError=>e
    @participating=false;log('LATE_JOIN_ERROR',e.class,e.message);false
  end
end

if defined?(Game_Party) && Game_Party.method_defined?(:battle_members)
  class Game_Party
    alias_method :bs2_proximity_orig_members,:battle_members
    def battle_members(*args,&block)
      rows=bs2_proximity_orig_members(*args,&block)
      if equal?($game_party) && BS2CoopGuestSlot.battle_active?
        rows=rows.select{|a|a.id==BS2CoopGuestSlot.guest_id} if BS2CoopGuestSlot.host_left?
        rows=rows.reject{|a|a.id==BS2CoopGuestSlot.guest_id} unless BS2CoopGuestSlot.participating?
        rows
      else
        rows
      end
    end
  end
end
if defined?(BattleManager)
  singleton=class << BattleManager;self;end
  if BattleManager.respond_to?(:setup)
    singleton.class_eval do
      alias_method :bs2_proximity_orig_setup,:setup
      def setup(*args,&block)
        BS2CoopGuestSlot.begin_proximity_battle
        result=bs2_proximity_orig_setup(*args,&block)
        BS2CoopGuestSlot.capture_escape_ratio
        result
      end
    end
  end
  if BattleManager.respond_to?(:process_defeat)
    singleton.class_eval do
      alias_method :bs2_proximity_orig_defeat,:process_defeat
      def process_defeat(*args,&block)
        return process_abort if BS2CoopGuestSlot.host_left?
        bs2_proximity_orig_defeat(*args,&block)
      end
    end
  end
  if BattleManager.respond_to?(:battle_end)
    singleton.class_eval do
      alias_method :bs2_proximity_orig_end,:battle_end
      def battle_end(*args,&block)
        bs2_proximity_orig_end(*args,&block)
      ensure
        BS2CoopGuestSlot.finish_proximity_battle
      end
    end
  end
end
if defined?(Scene_Battle) && Scene_Battle.method_defined?(:update)
  class Scene_Battle
    alias_method :bs2_proximity_orig_update,:update
    def update(*args,&block)
      result=bs2_proximity_orig_update(*args,&block)
      @bs2_join_ticks=(@bs2_join_ticks||0)+1
      if @bs2_join_ticks%6==1
        BS2CoopGuestSlot.try_join(self)
        BS2CoopGuestSlot.try_host_join(self)
      end
      if BS2CoopGuestSlot.host_left?
        bs2_update_departed_host_map
      elsif @bs2_departed_map
        bs2_close_departed_host_map
      end
      result
    end
    if method_defined?(:command_escape)
      alias_method :bs2_proximity_orig_escape,:command_escape
      def command_escape(*args,&block)
        return bs2_proximity_orig_escape(*args,&block) unless BS2CoopGuestSlot.participating? && !BS2CoopGuestSlot.host_left?
        result=BS2CoopGuestSlot.try_host_escape
        if result==:left || result==:failed
          turn_start
          return
        end
        @party_command_window.activate if @party_command_window
      end
    end
    def bs2_update_departed_host_map
      unless @bs2_departed_map
        BattleManager.replay_bgm_and_bgs if BattleManager.respond_to?(:replay_bgm_and_bgs)
        @bs2_departed_map=Spriteset_Map.new
        @bs2_departed_note=Sprite.new;@bs2_departed_note.bitmap=Bitmap.new(256,28);@bs2_departed_note.z=500
        @bs2_departed_note.x=8;@bs2_departed_note.y=8
        b=@bs2_departed_note.bitmap;b.fill_rect(0,0,256,28,Color.new(0,0,0,180));b.font.size=16;b.draw_text(0,0,256,28,'Guest fighting - you escaped',1)
        BS2CoopGuestSlot.log('HOST_MAP_VIEW_OPEN')
      end
      if @spriteset
        @spriteset.instance_variables.each do |iv|
          v=@spriteset.instance_variable_get(iv)
          v.visible=false if v.is_a?(Viewport)
        end
      end
      instance_variables.each do |iv|
        w=instance_variable_get(iv)
        w.hide if w.is_a?(Window) && !w.disposed?
      end
      player=$game_player
      if !player.moving? && !player.jumping? && Input.dir4!=0
        player.move_straight(Input.dir4)
      end
      last_x=player.instance_variable_get(:@real_x);last_y=player.instance_variable_get(:@real_y)
      Game_Character.instance_method(:update).bind(player).call
      player.send(:update_scroll,last_x,last_y)
      @bs2_departed_map.update
      BS2CoopProbe.tick if defined?(BS2CoopProbe)
      BS2CoopMapView.update_battle_marker(self) if defined?(BS2CoopMapView)
    rescue StandardError=>e
      BS2CoopGuestSlot.log('HOST_MAP_VIEW_ERROR',e.class,e.message) unless @bs2_departed_error
      @bs2_departed_error=true
    end
    def bs2_close_departed_host_map
      BS2CoopMapView.cleanup(self) if defined?(BS2CoopMapView)
      @bs2_departed_map.dispose if @bs2_departed_map
      if @bs2_departed_note && !@bs2_departed_note.disposed?
        @bs2_departed_note.bitmap.dispose;@bs2_departed_note.dispose
      end
      @bs2_departed_map=nil;@bs2_departed_note=nil;@bs2_departed_error=false
      BS2CoopHostAttack.resume_battle_audio if defined?(BS2CoopHostAttack) && BS2CoopGuestSlot.battle_active? && !BS2CoopGuestSlot.host_left?
      if @spriteset
        @spriteset.instance_variables.each do |iv|
          v=@spriteset.instance_variable_get(iv)
          v.visible=true if v.is_a?(Viewport)
        end
      end
      @status_window.show.refresh if @status_window && !@status_window.disposed?
      @log_window.show if @log_window && !@log_window.disposed?
      @actor_command_window.show if @actor_command_window && @actor_command_window.active
    end
    if method_defined?(:terminate)
      alias_method :bs2_departed_orig_terminate,:terminate
      def terminate(*args,&block)
        bs2_close_departed_host_map if @bs2_departed_map
        bs2_departed_orig_terminate(*args,&block)
      end
    end
  end
end
# Host can walk on the map while guest's battle remains authoritative, but cannot
# trigger new events/transfers until that battle resolves.
if defined?(Game_Player) && Game_Player.method_defined?(:start_map_event)
  class Game_Player
    alias_method :bs2_departed_orig_start_map_event,:start_map_event
    def start_map_event(*args,&block)
      return if BS2CoopGuestSlot.battle_active? && BS2CoopGuestSlot.host_left?
      bs2_departed_orig_start_map_event(*args,&block)
    end
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update)
  class Scene_Map
    alias_method :bs2_guest_slot_orig_update,:update
    def update(*args,&block)
      result=bs2_guest_slot_orig_update(*args,&block)
      begin
        @bs2_guest_spawn_ticks=(@bs2_guest_spawn_ticks||0)+1
        BS2CoopGuestSlot.spawn_guest if Input.trigger?(:F7) || @bs2_guest_spawn_ticks%30==1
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

