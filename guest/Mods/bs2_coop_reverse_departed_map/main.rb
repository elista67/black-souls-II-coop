# encoding: UTF-8
# Experimental departed-owner same-map view: no independent battle authority.
if ENV['BS2_REVERSE_JOIN_PRIVATE']=='1'
module BS2CoopReverseDepartedMap
  ROOT=File.expand_path(File.dirname(__FILE__))
  CONTROL_WINDOWS=[:@actor_command_window,:@party_command_window,:@enemy_window,
    :@actor_window,:@skill_window,:@item_window]
  @view=nil
  @notify_busy=false
  def self.enabled?
    ENV['BS2_REVERSE_OWNER_ESCAPE_PRIVATE']=='1'
  end
  def self.owner_departed?
    enabled? && defined?(BS2CoopReverseOwner) &&
      BS2CoopReverseOwner.respond_to?(:owner_departed?) &&
      BS2CoopReverseOwner.owner_departed?
  rescue StandardError
    false
  end
  def self.prepared?;!!@view;end
  def self.open?;!!(@view && @view[:map_view]);end
  def self.failed?;!!(@view && @view[:failed]);end
  # The guard is used before the detach commit too, and until explicit close.
  # A pending/failed view must never permit map actions or a save.
  def self.guarded?
    enabled? && (prepared? || owner_departed?)
  end
  def self.log(*row)
    File.open(File.join(ROOT,'departed-map.log'),'ab'){|f|f.puts(row.join(' '))}
  rescue StandardError
    nil
  end
  def self.notify_failure(reason)
    existed=@view && @view[:failed]
    @view[:failed]=true if @view
    return false if @notify_busy || existed || (!@view && @failure_without_view)
    @failure_without_view=true unless @view
    @notify_busy=true
    begin
      log('DEPARTED_MAP_HELD',reason)
      if defined?(BS2CoopReverseOwner) && BS2CoopReverseOwner.respond_to?(:departed_map_failed)
        BS2CoopReverseOwner.departed_map_failed(reason)
      end
    rescue StandardError=>e
      log('DEPARTED_MAP_CALLBACK_ERROR',e.class)
    ensure
      @notify_busy=false
    end
    false
  end
  def self.reject(kind)
    # Rate-limit repeated collision/menu attempts; no native text or assets.
    @blocked_at||={}
    now=Time.now
    if !@blocked_at[kind] || now-@blocked_at[kind]>1
      @blocked_at[kind]=now
      log('DEPARTED_MAP_BLOCKED',kind)
    end
    false
  end
  def self.native_scene?(scene)
    scene && defined?(Scene_Battle) && SceneManager.scene_is?(Scene_Battle) &&
      SceneManager.scene.equal?(scene) && $game_map && $game_player
  rescue StandardError
    false
  end
  def self.origin_valid?(origin)
    origin.is_a?(Array) && origin.length==3 && origin.all?{|v|v.is_a?(Integer)} &&
      origin[0]==51 && origin[0]==$game_map.map_id &&
      (0...$game_map.width).include?(origin[1]) &&
      (0...$game_map.height).include?(origin[2])
  end
  def self.current_graphic(player)
    return nil unless player.respond_to?(:character_name) && player.respond_to?(:character_index)
    name=player.character_name;index=player.character_index
    return nil unless name.is_a?(String) && index.is_a?(Integer) && (0..7).include?(index)
    [name.dup,index]
  end
  # Called while the real guest is still the native local player, before the
  # owner adapter removes its party ID. No roster or battle state is changed.
  def self.prepare(scene,origin)
    return false unless enabled? && !@view && !owner_departed? && native_scene?(scene)
    return false unless defined?(BS2CoopReverseOwner) && BS2CoopReverseOwner.respond_to?(:owner_departed?) &&
      BS2CoopReverseOwner.respond_to?(:departed_map_failed)
    return false unless origin_valid?(origin) && !$game_player.transfer? && !$game_map.interpreter.running?
    return false unless install_guards
    graphic=current_graphic($game_player)
    return false unless graphic && defined?(RPG::BGM) && RPG::BGM.respond_to?(:last) &&
      defined?(RPG::BGS) && RPG::BGS.respond_to?(:last) &&
      BattleManager.respond_to?(:replay_bgm_and_bgs)
    bgm=RPG::BGM.last;bgs=RPG::BGS.last
    return false unless bgm && bgs && bgm.respond_to?(:replay) && bgs.respond_to?(:replay)
    @failure_without_view=false
    @view={:scene=>scene,:map=>$game_map,:player=>$game_player,:origin=>origin.dup,
      :graphic=>graphic,:bgm=>bgm.clone,:bgs=>bgs.clone,:map_view=>nil,:note=>nil,
      :marker=>nil,:visuals=>{},:last_frame=>nil,:failed=>false}
    log('DEPARTED_MAP_PREPARED',*origin)
    true
  rescue StandardError=>e
    @view=nil
    log('DEPARTED_MAP_PREPARE_REJECTED',e.class)
    false
  end
  # Use on a denied or failed escape before any detached overlay exists.
  def self.cancel_prepare(scene)
    return false unless @view && @view[:scene].equal?(scene) && !open? && !owner_departed?
    @view=nil
    log('DEPARTED_MAP_PREPARE_CANCELLED')
    true
  end
  def self.player_matches?
    v=@view
    v && $game_map.equal?(v[:map]) && $game_player.equal?(v[:player]) &&
      $game_map.map_id==v[:origin][0] && current_graphic($game_player)==v[:graphic]
  rescue StandardError
    false
  end
  def self.guarded_player?(player)
    guarded? && (!@view || player.equal?(@view[:player]))
  end
  def self.native_views(scene)
    roots=[scene,scene.instance_variable_get(:@spriteset)].compact
    values=[]
    roots.each do |object|
      object.instance_variables.each do |iv|
        value=object.instance_variable_get(iv)
        if value.is_a?(Array)
          return nil if value.length>256
          values.concat(value)
        elsif value.is_a?(Hash)
          return nil if value.length>256
          values.concat(value.values)
        else
          values<<value
        end
        return nil if values.length>1024
      end
    end
    # Match the existing host departed-map policy: native sprites stay
    # intact, only direct windows and viewports are masked. Never look into
    # battlers, action graphs, native sprite internals or opaque objects.
    values.select{|v|v.is_a?(Viewport) || v.is_a?(Window)}.uniq
  end
  def self.mask_native(scene)
    v=@view
    targets=native_views(scene)
    return false unless targets
    targets.each do |object|
      next if object.disposed?
      id=object.object_id
      record=v[:visuals][id]
      if record
        return false unless record[0].equal?(object)
      else
        return false if v[:visuals].length>=256
        v[:visuals][id]=[object,object.visible]
      end
      object.visible=false
    end
    true
  rescue StandardError
    false
  end
  def self.make_note
    sprite=Sprite.new
    sprite.bitmap=Bitmap.new([Graphics.width,320].min,32)
    b=sprite.bitmap
    b.fill_rect(0,0,b.width,b.height,Color.new(0,0,0,200))
    b.font.size=16;b.draw_text(0,0,b.width,b.height,'Host fighting - walking only',1)
    sprite.x=8;sprite.y=8;sprite.z=500
    sprite
  rescue StandardError
    dispose_sprite(sprite) rescue nil
    raise
  end
  def self.make_marker
    sprite=Sprite.new;sprite.bitmap=Bitmap.new(86,28)
    b=sprite.bitmap;b.fill_rect(0,0,86,23,Color.new(38,5,8,210))
    b.font.size=15;b.font.bold=true;b.font.color=Color.new(255,195,90)
    b.draw_text(0,0,86,22,'BATTLE',1)
    b.fill_rect(40,23,6,5,Color.new(255,150,45))
    sprite.z=210;sprite.ox=43;sprite.oy=28;sprite
  rescue StandardError
    dispose_sprite(sprite) rescue nil
    raise
  end
  def self.dispose_sprite(sprite)
    return unless sprite && !sprite.disposed?
    bitmap=sprite.bitmap
    sprite.bitmap=nil
    bitmap.dispose if bitmap && !bitmap.disposed?
    sprite.dispose
  end
  def self.open_view(scene)
    v=@view
    return false unless owner_departed? && v && !v[:map_view] &&
      v[:scene].equal?(scene) && native_scene?(scene) && player_matches?
    # Using native map audio and native sprites only, just like the existing
    # departed-host implementation. Avoid Scene_Map and all map events.
    BattleManager.replay_bgm_and_bgs
    v[:map_view]=Spriteset_Map.new
    v[:note]=make_note
    v[:marker]=make_marker
    raise 'visual mask unavailable' unless mask_native(scene)
    raise 'local avatar changed' unless player_matches?
    log('DEPARTED_MAP_OPEN',*v[:origin])
    true
  rescue StandardError=>e
    begin
      if v
        v[:map_view].dispose if v[:map_view]
        dispose_sprite(v[:note]);dispose_sprite(v[:marker])
        v[:map_view]=nil;v[:note]=nil;v[:marker]=nil
        v[:visuals].each_value{|object,visible|object.visible=visible unless object.disposed?}
        v[:bgm].replay;v[:bgs].replay
      end
    rescue StandardError=>cleanup_error
      log('DEPARTED_MAP_OPEN_CLEANUP_ERROR',cleanup_error.class)
    end
    notify_failure(e.class.to_s)
  end
  def self.control_window_active?(scene)
    CONTROL_WINDOWS.any? do |iv|
      w=scene.instance_variable_get(iv)
      w && !w.disposed? && w.active
    end
  end
  def self.update_marker
    v=@view;marker=v[:marker];o=v[:origin]
    marker.x=($game_map.adjust_x(o[1])*32+16).to_i
    marker.y=($game_map.adjust_y(o[2])*32).to_i
    marker.visible=marker.x>=-43 && marker.x<=Graphics.width+43 &&
      marker.y>=-28 && marker.y<=Graphics.height+28
  end
  # The owner adapter calls this before every detached native advance.
  # It must separately intercept actual host-clone selection before input;
  # the overlay does not select or deactivate a host command for it.
  def self.before_frame(scene)
    return true unless owner_departed?
    return notify_failure('owner_departed_without_prepare') unless @view
    return false if @view[:failed]
    return notify_failure('native_scene_changed') unless native_scene?(scene) && @view[:scene].equal?(scene)
    return notify_failure('local_avatar_or_map_changed') unless player_matches?
    return notify_failure('unexpected_map_transfer') if $game_player.transfer?
    return notify_failure('unexpected_map_interpreter') if $game_map.interpreter.running?
    return notify_failure('native_control_window_active') if control_window_active?(scene)
    true
  rescue StandardError=>e
    notify_failure(e.class.to_s)
  end
  # Called exactly once after the owner's existing Scene_Battle frame or
  # remote-input hold frame. Never Graphics.update/Input.update/Scene_Map
  # or native battle advancement here. allow_movement=false on stale/held
  # state; native control windows must never read local movement as host input.
  def self.after_frame(scene,allow_movement=true)
    return false unless enabled?
    return notify_failure('owner_departed_without_prepare') if owner_departed? && !@view
    return false unless @view
    return false unless owner_departed?
    v=@view
    return false if v[:failed]
    return false unless before_frame(scene)
    return false unless open? || open_view(scene)
    frame=Graphics.frame_count
    return true if v[:last_frame]==frame
    v[:last_frame]=frame
    return notify_failure('native_visual_mask_failed') unless mask_native(scene)
    # Native remote input adapter is responsible for deactivating control
    # windows. If it did not, stop the owner lane instead of steering the
    # real host clone with local input.
    return notify_failure('native_control_window_active') if control_window_active?(scene)
    player=v[:player]
    if allow_movement && !$game_message.busy? && !scene.send(:scene_changing?)
      if !player.moving? && !player.jumping? && Input.dir4!=0
        player.move_straight(Input.dir4)
      end
      oldx=player.instance_variable_get(:@real_x);oldy=player.instance_variable_get(:@real_y)
      Game_Character.instance_method(:update).bind(player).call
      player.send(:update_scroll,oldx,oldy)
    end
    return notify_failure('unexpected_map_side_effect') if player.transfer? || $game_map.interpreter.running?
    return notify_failure('local_avatar_changed') unless player_matches?
    v[:map_view].update
    BS2CoopProbe.tick if allow_movement && defined?(BS2CoopProbe)
    update_marker
    true
  rescue StandardError=>e
    notify_failure(e.class.to_s)
  end
  # Rejoin: call after the real owner actor is restored to the native roster,
  # before native turn_start; restore visual/audio state, not combat state.
  # Terminal: restore_battle=false, before native Scene_Map/terminate; no
  # battle music replay, map scene owns normal audio.
  def self.close(scene,restore_battle=true)
    v=@view
    return true unless v
    return notify_failure('overlay_close_scene_mismatch') unless v[:scene].equal?(scene)
    was_open=!!v[:map_view]
    begin
      if v[:map_view]
        v[:map_view].dispose
        v[:map_view]=nil
      end
      dispose_sprite(v[:note]);v[:note]=nil
      dispose_sprite(v[:marker]);v[:marker]=nil
      if restore_battle && was_open
        v[:visuals].each_value do |object,visible|
          object.visible=visible unless object.disposed?
        end
        [:@status_window,:@actor_window].each do |iv|
          w=scene.instance_variable_get(iv)
          w.refresh if w && !w.disposed? && w.respond_to?(:refresh)
        end
        v[:bgm].replay;v[:bgs].replay
      end
      log('DEPARTED_MAP_CLOSED',restore_battle ? 1 : 0,$game_map.map_id,$game_player.x,$game_player.y)
      @view=nil
      @failure_without_view=false
      true
    rescue StandardError=>e
      notify_failure(e.class.to_s)
    end
  end
  def self.menu_scene?(klass)
    klass.is_a?(Class) && ((defined?(Scene_MenuBase) && klass<=Scene_MenuBase) ||
      klass.name.to_s=~/\AScene_(?:Menu|Item|Skill|Equip|Status|Save|Load|File|Shop|Options|Config|Formation)\z/)
  rescue StandardError
    false
  end
  def self.block_scene?(klass)
    return false unless guarded?
    # Native process_victory/process_abort use SceneManager.return, not
    # a new Scene_Map call/goto during the live overlay. Permit only a
    # terminal map entry after the owner has explicitly closed this view.
    return false if !@view && defined?(Scene_Map) && klass==Scene_Map
    if menu_scene?(klass)
      reject('menu')
    else
      notify_failure('unexpected_scene_change')
    end
    true
  end
end

# Install guard aliases only at the first successful prepare, after every
# native/mod wrapper has loaded. Outermost guards must stop a Game_Event
# before legacy event/solo handlers can submit requests.
module BS2CoopReverseDepartedMap
  def self.install_guards
    return true if @guards_installed
    return false unless enabled? && !@guards_failed
    required=[[Game_Player,:start_map_event],[Game_Player,:reserve_transfer],
      [Game_Player,:perform_transfer],[Game_Player,:refresh],[Game_Event,:start],
      [Scene_Map,:call_menu],[Scene_Battle,:terminate],
      [SceneManager.singleton_class,:call],[SceneManager.singleton_class,:goto],
      [DataManager.singleton_class,:save_game],[DataManager.singleton_class,:save_game_without_rescue]]
    return false unless required.all?{|klass,method|klass.method_defined?(method) || klass.private_method_defined?(method)}
    if defined?(Game_Player)
      Game_Player.class_eval do
        if method_defined?(:start_map_event) || private_method_defined?(:start_map_event)
          alias_method :bs2_reverse_departed_orig_start_map_event,:start_map_event
          def start_map_event(*args,&block)
            return BS2CoopReverseDepartedMap.reject('map_event') if BS2CoopReverseDepartedMap.guarded?
            bs2_reverse_departed_orig_start_map_event(*args,&block)
          end
        end
        if method_defined?(:reserve_transfer) || private_method_defined?(:reserve_transfer)
          alias_method :bs2_reverse_departed_orig_reserve_transfer,:reserve_transfer
          def reserve_transfer(*args,&block)
            return BS2CoopReverseDepartedMap.notify_failure('native_transfer_attempt') if BS2CoopReverseDepartedMap.guarded?
            bs2_reverse_departed_orig_reserve_transfer(*args,&block)
          end
        end
        if method_defined?(:perform_transfer) || private_method_defined?(:perform_transfer)
          alias_method :bs2_reverse_departed_orig_perform_transfer,:perform_transfer
          def perform_transfer(*args,&block)
            return BS2CoopReverseDepartedMap.notify_failure('native_transfer_attempt') if BS2CoopReverseDepartedMap.guarded? && transfer?
            bs2_reverse_departed_orig_perform_transfer(*args,&block)
          end
        end
        if method_defined?(:refresh) || private_method_defined?(:refresh)
          alias_method :bs2_reverse_departed_orig_refresh,:refresh
          def refresh(*args,&block)
            # While the only party battle member is a host clone, native
            # refresh would point the guest's map graphic at the wrong leader.
            return nil if BS2CoopReverseDepartedMap.guarded_player?(self)
            bs2_reverse_departed_orig_refresh(*args,&block)
          end
        end
      end
    end
    if defined?(Game_Event) && (Game_Event.method_defined?(:start) || Game_Event.private_method_defined?(:start))
      Game_Event.class_eval do
        alias_method :bs2_reverse_departed_orig_event_start,:start
        def start(*args,&block)
          return BS2CoopReverseDepartedMap.reject('map_event') if BS2CoopReverseDepartedMap.guarded?
          bs2_reverse_departed_orig_event_start(*args,&block)
        end
      end
    end
    if defined?(Scene_Map) && (Scene_Map.method_defined?(:call_menu) || Scene_Map.private_method_defined?(:call_menu))
      Scene_Map.class_eval do
        alias_method :bs2_reverse_departed_orig_menu,:call_menu
        def call_menu(*args,&block)
          return BS2CoopReverseDepartedMap.reject('menu') if BS2CoopReverseDepartedMap.guarded?
          bs2_reverse_departed_orig_menu(*args,&block)
        end
      end
    end
    if defined?(SceneManager)
      SceneManager.singleton_class.class_eval do
        if method_defined?(:call) || private_method_defined?(:call)
          alias_method :bs2_reverse_departed_orig_scene_call,:call
          def call(klass,*args,&block)
            return false if BS2CoopReverseDepartedMap.block_scene?(klass)
            bs2_reverse_departed_orig_scene_call(klass,*args,&block)
          end
        end
        if method_defined?(:goto) || private_method_defined?(:goto)
          alias_method :bs2_reverse_departed_orig_scene_goto,:goto
          def goto(klass,*args,&block)
            return false if BS2CoopReverseDepartedMap.block_scene?(klass)
            bs2_reverse_departed_orig_scene_goto(klass,*args,&block)
          end
        end
      end
    end
    if defined?(DataManager)
      DataManager.singleton_class.class_eval do
        if method_defined?(:save_game) || private_method_defined?(:save_game)
          alias_method :bs2_reverse_departed_orig_save_game,:save_game
          def save_game(*args,&block)
            return BS2CoopReverseDepartedMap.reject('save') if BS2CoopReverseDepartedMap.guarded?
            bs2_reverse_departed_orig_save_game(*args,&block)
          end
        end
        if method_defined?(:save_game_without_rescue) || private_method_defined?(:save_game_without_rescue)
          alias_method :bs2_reverse_departed_orig_save_direct,:save_game_without_rescue
          def save_game_without_rescue(*args,&block)
            return BS2CoopReverseDepartedMap.reject('save') if BS2CoopReverseDepartedMap.guarded?
            bs2_reverse_departed_orig_save_direct(*args,&block)
          end
        end
      end
    end
    # Fallback cleanup only: the owner should close explicitly before terminal
    # settlement or rejoin. Never restore battle audio on native termination.
    if defined?(Scene_Battle) && (Scene_Battle.method_defined?(:terminate) || Scene_Battle.private_method_defined?(:terminate))
      Scene_Battle.class_eval do
        alias_method :bs2_reverse_departed_orig_terminate,:terminate
        def terminate(*args,&block)
          BS2CoopReverseDepartedMap.close(self,false) if BS2CoopReverseDepartedMap.prepared?
          bs2_reverse_departed_orig_terminate(*args,&block)
        end
      end
    end
    @guards_installed=true
    log('HOOK private runtime guards')
    true
  rescue StandardError=>e
    @guards_failed=true
    log('DEPARTED_MAP_GUARD_INSTALL_ERROR',e.class)
    false
  end
end
end
