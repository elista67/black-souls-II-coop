# encoding: UTF-8
# Opt-in host-led map transitions. F8 toggles following; default off for independent exploration.
# Never forces a transfer while guest is in dialogue, event or battle.
module BS2CoopFollowHost
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  @warped=false
  @enabled=false
  @last_host_map=nil
  @pending=nil
  @last_attempt=nil
  def self.saving_blocked?; @warped; end
  def self.enabled?; @enabled; end
  def self.log(*v)
    File.open(File.join(ROOT,'follow-host.log'),'ab'){|f|f.puts(v.join(' '))}
  rescue StandardError
    nil
  end
  def self.read_fresh(filename,magic)
    path=File.join(IPC,filename)
    return nil if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f|f.read(4097)}
    return nil unless raw && raw.bytesize<=4096 && raw[-1,1]=="\n"
    rows=raw.split("\n")
    h=rows.shift.to_s.split("\t")
    return nil unless h[0]==magic && h[1]=='online' && h[2]=='2'
    [h,rows]
  rescue IOError,SystemCallError
    nil
  end
  def self.host_position
    current=read_fresh('peers.tsv','BS2COOP1')
    return nil unless current
    peer=current[1].find{|row|row.split("\t")[0]=='1'}
    return nil unless peer
    a=peer.split("\t")
    return nil unless a.length==6 && a.all?{|v|v=~/\A[0-9]{1,16}\z/}
    id,map,x,y,d,seq=a.map{|v|v.to_i}
    return nil if map<1 || map>999999 || ![2,4,6,8].include?(d)
    [map,x,y,d,seq]
  end
  def self.safe?
    $game_player && $game_map && $game_message &&
      !$game_map.interpreter.running? && !$game_message.busy? && !$game_player.transfer?
  end
  def self.request_transfer(pos)
    return false unless safe? && defined?(BS2Progress) && BS2Progress.class_ready? && BS2Progress.saving_blocked? && defined?(BS2CoopGuestCharacter) && BS2CoopGuestCharacter.native_identity_ready?(true)
    return false if BS2Progress::INTRO_MAPS.include?(pos[0])
    battle=read_fresh('battle-observation.tsv','BS2OBS1')
    return false if battle && battle[0][4]=='active'
    map,x,y,d,seq=pos
    return true if map==$game_map.map_id
    return false unless $data_mapinfos && $data_mapinfos[map]
    info=load_data(sprintf('Data/Map%03d.rvdata2',map))
    return false if !info || x>=info.width || y>=info.height
    @warped=true
    $game_player.reserve_transfer(map,x,y,d)
    log('FOLLOW_REQUEST',map,x,y,d,seq)
    true
  rescue StandardError => e
    log('FOLLOW_ERROR',e.class,e.message)
    false
  end
  def self.toggle
    if @enabled
      @enabled=false;@pending=nil;@last_host_map=nil
      log('FOLLOW_DISABLED')
      return
    end
    return unless defined?(BS2Progress) && BS2Progress.class_ready? && BS2Progress.saving_blocked? && defined?(BS2CoopGuestCharacter) && BS2CoopGuestCharacter.native_identity_ready?(true)
    pos=host_position
    return unless pos && $game_map && !BS2Progress::INTRO_MAPS.include?(pos[0])
    @enabled=true
    @last_host_map=pos[0]
    @pending=pos
    log('FOLLOW_ENABLED',pos[0])
    tick
  end
  def self.tick
    return if defined?(BS2CoopSolo) && BS2CoopSolo.guest_busy?
    return unless @enabled && $game_map && defined?(BS2Progress) && BS2Progress.class_ready? && BS2Progress.saving_blocked? && defined?(BS2CoopGuestCharacter) && BS2CoopGuestCharacter.native_identity_ready?(true)
    pos=host_position
    unless pos
      @pending=nil
      return
    end
    map=pos[0]
    if @last_host_map && map!=@last_host_map
      log('HOST_MAP_CHANGED',@last_host_map,map)
    end
    @last_host_map=map
    # Opt-in follows map changes, not individual movement. A missed transfer
    # or reconnect is retried when the guest is idle, never during a fight.
    if $game_map.map_id==map
      @pending=nil
      return
    end
    @pending=pos
    if @last_attempt.nil? || Time.now-@last_attempt>0.8
      @last_attempt=Time.now
      @pending=nil if request_transfer(@pending)
    end
  rescue StandardError => e
    log('FOLLOW_TICK_ERROR',e.class,e.message)
    @enabled=false;@pending=nil
  end
end
# Small guest-only status indicator; disposed with the map scene.
class BS2CoopFollowHud
  WIDTH=118;HEIGHT=26
  attr_reader :sprite,:label
  def initialize
    @sprite=Sprite.new;@sprite.bitmap=Bitmap.new(WIDTH,HEIGHT)
    @sprite.z=300;@sprite.visible=false;@label=nil
  end
  def update
    state=defined?(BS2Progress) ? BS2Progress.read_state : nil
    visible=!!(state && state[:role]==2 && BS2Progress.saving_blocked? && $game_map && $game_map.map_id!=1)
    @sprite.visible=visible
    return unless visible
    @sprite.x=[Graphics.width-WIDTH-8,0].max;@sprite.y=8
    text=BS2CoopFollowHost.enabled? ? 'F8: ON' : 'F8: OFF'
    return if @label==text
    @label=text;bitmap=@sprite.bitmap;bitmap.clear
    bitmap.fill_rect(0,0,WIDTH,HEIGHT,Color.new(0,0,0,170))
    bitmap.font.name=['Arial','VL Gothic'];bitmap.font.size=17;bitmap.font.bold=true
    bitmap.font.color=BS2CoopFollowHost.enabled? ? Color.new(130,240,150) : Color.new(220,220,220)
    bitmap.draw_text(0,0,WIDTH,HEIGHT,text,1)
  end
  def dispose
    return if @sprite.disposed?
    @sprite.bitmap.dispose if @sprite.bitmap && !@sprite.bitmap.disposed?
    @sprite.dispose
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update)
  class Scene_Map
    alias_method :bs2_follow_orig_update,:update
    def update(*args,&block)
      result=bs2_follow_orig_update(*args,&block)
      begin
        BS2CoopFollowHost.toggle if Input.trigger?(:F8)
        @bs2_follow_ticks=(@bs2_follow_ticks || 0)+1
        BS2CoopFollowHost.tick if @bs2_follow_ticks%6==1
        @bs2_follow_hud ||= BS2CoopFollowHud.new
        @bs2_follow_hud.update
      rescue StandardError => e
        BS2CoopFollowHost.log('INPUT_ERROR',e.class)
      end
      result
    end
    if method_defined?(:terminate)
      alias_method :bs2_follow_hud_orig_terminate,:terminate
      def terminate(*args,&block)
        @bs2_follow_hud.dispose if @bs2_follow_hud
        @bs2_follow_hud=nil
        bs2_follow_hud_orig_terminate(*args,&block)
      end
    end
  end
end
if defined?(DataManager)
  singleton=class << DataManager;self;end
  [:save_game,:save_game_without_rescue].each do |method|
    original=('bs2_follow_orig_'+method.to_s).to_sym
    if DataManager.respond_to?(method)
      singleton.class_eval do
        alias_method original,method
        define_method(method) do |*args,&block|
          if BS2CoopFollowHost.saving_blocked?
            BS2CoopFollowHost.log('SAVE_BLOCKED follow test')
            false
          else
            send(original,*args,&block)
          end
        end
      end
    end
  end
end
