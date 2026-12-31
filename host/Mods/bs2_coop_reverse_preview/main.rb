# encoding: UTF-8
# Experimental reverse host battle preview with native RGSS3 sprites and status.
if ENV['BS2_REVERSE_JOIN_PRIVATE']=='1'
module BS2CoopReversePreview
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  @active=false
  def self.active?; @active; end
  def self.active=(value); @active=value; end
  def self.log(*v)
    File.open(File.join(ROOT,'native-preview.log'),'ab'){|f|f.puts(v.join(' '))}
  rescue StandardError
    nil
  end
  def self.explicit_battle_end?
    status=BS2CoopReverseWire.status
    return false unless status
    !BS2CoopReverseWire.active_preview_phase?(status[:phase])
  end
  # Optional tagged display rows share the parent stats generation and roster.
  # Native draw_actor_icons consumes these same combined arrays. Malformed or
  # absent optional data falls back to the original isolated mirror getters.
  def self.status_icons(rows,actors,enemies)
    raw=rows.select{|row|row.start_with?("I\t")}.map{|row|row[2..-1]}
    return nil if raw.empty? || raw.join('|').bytesize>1400
    expected=[['A',actors],['E',enemies]].map{|side,rs|rs.map{|r|[side,r[0],r[1]]}}.flatten(1)
    return nil unless raw.length==expected.length
    found={};total=0
    raw.each do |line|
      fields=line.split(',',-1)
      return nil unless fields.length>=3 && fields.length<=27 && ['A','E'].include?(fields[0]) &&
        fields[1]=~/\A[1-9][0-9]{0,5}\z/ && fields[2]=~/\A(?:0|[1-9][0-9]?)\z/
      key=[fields[0],fields[1].to_i,fields[2].to_i]
      return nil unless expected.include?(key) && !found.has_key?(key)
      pairs=fields[3..-1]
      return nil unless pairs.all?{|v|v=~/\A[SB][1-9][0-9]{0,3}:(?:-1|0|[1-9][0-9]{0,3})\z/}
      total+=pairs.length
      found[key]=['S','B'].map{|kind|pairs.select{|v|v[0,1]==kind}.map{|v|v[1..-1].split(':').map{|n|n.to_i}}}
    end
    total<=96 ? found : nil
  end
  def self.snapshot
    status=BS2CoopReverseWire.status
    return nil unless status && BS2CoopReverseWire.active_preview_phase?(status[:phase])
    obs=BS2CoopReverseWire.observation(status)
    stats=BS2CoopReverseWire.stats(status)
    return nil unless obs && stats && obs[0].length==8 && obs[0][4]=='active' && stats[0].length==4 && stats[0][3]==obs[0][3]
    troop=obs[0][5].to_i
    return nil unless troop>0 && troop==status[:troop] && $data_troops[troop]
    return nil unless defined?(BS2CoopReverseHostJoin) && BS2CoopReverseHostJoin.reviewed_encounter?(status[:origin][0],status[:event],troop)
    multi=BS2CoopReverseHostJoin.multi_enemy_roster(status[:origin][0],status[:event],troop)
    return nil if multi && ($data_troops[troop].members.map{|m|[m.enemy_id,m.hidden]}!=multi.map{|id|[id,false]} ||
      !BS2CoopReverseHostJoin.reviewed_tier1_single_troop?($data_troops[troop],troop) ||
      !BS2CoopReverseHostJoin.reviewed_tier2_troop?($data_troops[troop],troop) ||
      !BS2CoopReverseHostJoin.reviewed_t8_troop?($data_troops[troop],troop))
    actors=[];enemies=[]
    stats[1].each do |row|
      f=row.split("\t")
      next unless f.length==9 && ['A','E'].include?(f[0]) && f[1..-1].all?{|v|v=~/\A[0-9]{1,9}\z/}
      vals=f[1..-1].map{|v|v.to_i}
      next unless vals[0]>0 && vals[3]>0 && vals[2]<=vals[3] && vals[4]<=vals[5] && vals[6]<=100 && vals[7]<=1000
      (f[0]=='A' ? actors : enemies) << vals
    end
    # Existing owner stays authoritative; a reviewed owner-departed phase
    # permits only the same host clone as sole native roster member.
    detached=BS2CoopReverseWire.detached_phase?(status[:phase])
    left_rows=obs[1].select{|row|row.start_with?("H\t")}
    return nil unless (detached ? left_rows==["H\t1"] : left_rows.empty?)
    expected_ids=detached ? [status[:host_actor]] : [status[:owner_actor],status[:host_actor]]
    expected_indexes=detached ? [0] : [0,1]
    return nil unless actors.map{|a|a[0]}.sort==expected_ids.sort && actors.map{|a|a[1]}.sort==expected_indexes
    return nil if enemies.empty? || enemies.length>8 || enemies.map{|e|e[1]}.uniq.length!=enemies.length
    return nil if multi && enemies.sort_by{|e|e[1]}.map{|e|e[0,2]}!=multi.each_with_index.map{|id,i|[id,i]}
    loc=obs[1].find{|row|row.start_with?('P' + "\t")}
    meta=nil
    if loc
      v=loc.split("\t");return nil unless v.length==5 && v[1..-1].all?{|x|x=~/\A[0-9]{1,6}\z/}
      map,x,y,id=v[1..-1].map{|x|x.to_i}
      return nil unless id==status[:host_actor] && id>0 && [map,x,y]==status[:origin] && actors.any?{|a|a[0]==id} &&
        (detached || actors.any?{|a|a[0]==status[:owner_actor]})
      meta={:map=>map,:x=>x,:y=>y,:host=>id}
    end
    escape=nil
    er=obs[1].find{|row|row.start_with?("R\t")}
    if er
      a=er.split("\t");escape=[a[1].to_i,a[2].to_i,a[3]=='1'] if a.length==4 && a[1]=~/\A[0-9]{1,16}\z/ && a[2]=~/\A[0-9]{1,6}\z/ && ['0','1'].include?(a[3])
    end
    cue=nil
    m=obs[1].find{|row|row.start_with?("M\t")}
    if m
      a=m.split("\t",-1)
      if a.length==4 && a[1]=~/\A(?:[a-f0-9]{2}){0,40}\z/ && a[2]=~/\A[0-9]{1,3}\z/ && a[3]=~/\A[0-9]{1,3}\z/
        name=[a[1]].pack('H*').force_encoding('UTF-8')
        cue=[name,a[2].to_i,a[3].to_i] if name.valid_encoding? && !name.include?('/') && !name.include?("\\") && !name.include?(':') && !name.include?('..') && (0..100).include?(a[2].to_i) && (50..150).include?(a[3].to_i)
      end
    end
    return nil unless meta && BS2CoopReverseWire.same_status?(status)
    {:lease=>status[:lease],:offer=>status[:offer],:seq=>obs[0][3].to_i,:phase=>status[:phase],:detached=>detached,:troop=>troop,:actors=>actors,:enemies=>enemies,:icons=>status_icons(stats[1],actors,enemies),:multi_enemy_roster=>multi,:participation=>meta,:escape=>escape,:bgm=>cue}
  end
  def self.host_input_alive?(id)
    snap=snapshot;meta=snap && snap[:participation]
    row=snap && snap[:actors].find{|a|a[0]==id}
    !!(row && row[2]>0 && (!meta || meta[:host]==id))
  end
  def self.enter
    return if @active || !defined?(BS2CoopReverseHostJoin)
    snap=snapshot
    return unless snap && snap[:phase]=='joined' && $game_party && !$game_party.in_battle && $game_player && BS2Progress.safe_map?
    return unless $game_map.map_id==snap[:participation][:map]
    return unless BS2CoopReverseHostJoin.preview_ready?(snap[:lease],snap[:offer])
    @active=true
    SceneManager.call(Scene_CoopReverseHostPreview)
  rescue StandardError=>e
    @active=false
    log('REVERSE_ENTER_ERROR',e.class,e.message)
  end
end

class Scene_CoopReverseHostPreview < Scene_Base
  def start
    super
    @swapped=false
    capture_map_audio
    @created=[]
    @seq=-1
    @snapshot=BS2CoopReversePreview.snapshot
    raise 'No active remote battle snapshot' unless @snapshot
    @last_detached=@snapshot[:detached]
    # Clone all save-serializable world objects before switching globals.
    isolated_switches=Marshal.load(Marshal.dump($game_switches))
    isolated_variables=Marshal.load(Marshal.dump($game_variables))
    isolated_self_switches=Marshal.load(Marshal.dump($game_self_switches))
    isolated_system=Marshal.load(Marshal.dump($game_system))
    isolated_map=Marshal.load(Marshal.dump($game_map))
    isolated_player=Marshal.load(Marshal.dump($game_player))
    @old_switches=$game_switches
    @old_variables=$game_variables
    @old_self_switches=$game_self_switches
    @old_system=$game_system
    @old_map=$game_map
    @old_player=$game_player
    @old_message=$game_message
    @old_party=$game_party
    @old_troop=$game_troop
    @old_actors=$game_actors
    @old_temp=$game_temp
    @old_actor_length=$data_actors.length
    @swapped=true
    $game_switches=isolated_switches
    $game_variables=isolated_variables
    $game_self_switches=isolated_self_switches
    $game_system=isolated_system
    $game_map=isolated_map
    $game_player=isolated_player
    $game_message=Game_Message.new
    $game_temp=Game_Temp.new
    $game_actors=Game_Actors.new
    $game_party=Game_Party.new
    $game_troop=Game_Troop.new
    profiles=defined?(BS2CoopAvatar) ? BS2CoopAvatar.profiles : {}
    host_profile=profiles[1];guest_profile=profiles[2]
    escrow=BS2CoopReverseWire.host_profile_state(@snapshot[:lease],@snapshot[:offer])
    raise 'Missing reverse escrow or profiles' unless host_profile && guest_profile && escrow
    host_char=escrow[:character];host_fidelity=escrow[:fidelity]
    @authority_to_local={};@local_to_authority={}
    ids=[]
    @snapshot[:actors].sort_by{|a|a[1]}.each do |row|
      authority_id=row[0]
      remote_self=authority_id==@snapshot[:participation][:host]
      profile=remote_self ? host_profile : guest_profile
      template=remote_self ? host_char[:template] : profile[:actor]
      klass=remote_self ? host_char[:class_id] : profile[:class_id]
      level=remote_self ? host_char[:level] : profile[:level]
      base=$data_actors[template]
      raise 'Missing local reverse actor template' unless base && $data_classes[klass]
      local_id=$data_actors.length
      raise 'Invalid temporary actor ID' unless local_id>0 && local_id<=999999 && !$data_actors[local_id]
      copy=Marshal.load(Marshal.dump(base));copy.id=local_id;copy.class_id=klass
      copy.initial_level=[[level,1].max,copy.max_level].min
      copy.name=profile[:name].empty? ? (remote_self ? 'Host' : 'Guest') : profile[:name]
      $data_actors[local_id]=copy;@created << local_id
      @authority_to_local[authority_id]=local_id;@local_to_authority[local_id]=authority_id
      actor=$game_actors[local_id]
      raise 'Cannot create reverse preview actor' unless actor
      if remote_self
        raise 'Invalid mirror equipment slots' unless BS2CoopGuestCharacter.bind_template_slots(actor,template)
        raise 'Cannot apply local host escrow to mirror' unless BS2CoopGuestCharacter.apply(actor,host_char)
        actor.instance_variable_set(:@skills,host_fidelity[:learned].dup)
        actual={:params=>(0..7).map{|i|actor.param(i).to_i},:skills=>actor.skills.map{|skill|skill.id}.sort.uniq,:learned=>actor.instance_variable_get(:@skills).sort.uniq,:attack=>actor.attack_skill_id,:guard=>actor.guard_skill_id,:clean=>true}
        raise 'Host mirror fidelity mismatch' unless actual==host_fidelity
      end
      setup_mirror_battler(actor,row)
      ids << local_id
    end
    $game_party.instance_variable_set(:@actors,ids)
    $game_party.instance_variable_set(:@in_battle,true)
    $game_troop.setup(@snapshot[:troop])
    $game_troop.instance_variable_set(:@in_battle,true)
    apply_snapshot(@snapshot)
    apply_battle_audio(@snapshot)
    @spriteset=Spriteset_Battle.new
    @status_window=Window_BattleStatus.new
    @status_window.openness=255
    @status_window.y=Graphics.height-@status_window.height
    @status_window.refresh
    BS2CoopReversePreview.log('NATIVE_VIEW_OPEN',@snapshot[:troop],ids.join(','))
  rescue StandardError => e
    BS2CoopReversePreview.log('NATIVE_VIEW_ERROR',e.class,e.message)
    cleanup_visual
    restore_world
    SceneManager.return
  end
  def setup_mirror_battler(battler,row,icons=nil)
    singleton=class << battler;self;end
    unless battler.instance_variable_get(:@bs2_mirror_prepared)
      singleton.class_eval do
        define_method(:mhp){@bs2_preview_mhp}
        define_method(:mmp){@bs2_preview_mmp}
        # Read-only native HUD getter override, restricted to throwaway
        # mirror battlers. Never change @states/@buffs or their counters.
        alias_method :bs2_original_state_icons,:state_icons
        alias_method :bs2_original_buff_icons,:buff_icons
        alias_method :bs2_original_state_turns,:state_turns
        alias_method :bs2_original_buff_turns,:buff_turns
        define_method(:state_icons){@bs2_preview_icons ? @bs2_preview_icons[0].map{|p|p[0]} : bs2_original_state_icons}
        define_method(:buff_icons){@bs2_preview_icons ? @bs2_preview_icons[1].map{|p|p[0]} : bs2_original_buff_icons}
        define_method(:state_turns){@bs2_preview_icons ? @bs2_preview_icons[0].map{|p|p[1]} : bs2_original_state_turns}
        define_method(:buff_turns){@bs2_preview_icons ? @bs2_preview_icons[1].map{|p|p[1]} : bs2_original_buff_turns}
      end
      battler.instance_variable_set(:@bs2_mirror_prepared,true)
    end
    battler.instance_variable_set(:@bs2_preview_icons,icons)
    battler.instance_variable_set(:@bs2_preview_mhp,row[3])
    battler.instance_variable_set(:@bs2_preview_mmp,row[5])
    battler.instance_variable_set(:@hp,row[2])
    states=battler.instance_variable_get(:@states)
    if states.is_a?(Array) && battler.respond_to?(:death_state_id)
      death=battler.death_state_id
      if row[2]==0;states.push(death) unless states.include?(death);else;states.delete(death);end
    end
    battler.instance_variable_set(:@mp,row[4])
    battler.instance_variable_set(:@tp,row[6])
    if defined?(ATB::MAX_AP)
      battler.instance_variable_set(:@ap,(row[7]*ATB::MAX_AP.to_f/1000).to_i)
    end
  end
  def apply_snapshot(snap)
    raise 'Reverse lease changed' unless snap[:lease]==@snapshot[:lease] && snap[:offer]==@snapshot[:offer]
    authority_ids=snap[:actors].map{|a|a[0]}
    if snap[:detached]
      expected=[snap[:participation][:host]]
      raise 'Unexpected departed reverse roster' unless authority_ids==expected && @authority_to_local.has_key?(expected[0]) && @authority_to_local.size==2
    else
      raise 'Reverse roster changed' unless authority_ids.sort==@authority_to_local.keys.sort
    end
    changed=@last_detached!=snap[:detached]
    @last_detached=snap[:detached]
    ordered=snap[:actors].sort_by{|a|a[1]}.map{|a|@authority_to_local[a[0]]}
    if changed
      @native_deferred=nil
      close_native_command
      BS2CoopReversePreview.log(snap[:detached] ? 'REVERSE_HOST_OWNER_DEPARTED_VIEW' : 'REVERSE_HOST_OWNER_REJOINED_VIEW',snap[:lease],snap[:offer],snap[:seq])
    end
    $game_party.instance_variable_set(:@actors,ordered)
    snap[:actors].each do |row|
      actor=$game_actors[@authority_to_local[row[0]]]
      raise 'Reverse actor mismatch' unless actor && $game_party.battle_members.include?(actor)
      setup_mirror_battler(actor,row,snap[:icons] && snap[:icons][['A',row[0],row[1]]])
    end
    if snap[:multi_enemy_roster]
      expected=snap[:multi_enemy_roster].each_with_index.map{|id,i|[id,i]}
      raise 'Reverse multi-enemy local troop mismatch' unless $game_troop.members.map{|e|[e.enemy_id,e.index]}==expected
    end
    snap[:enemies].each do |row|
      enemy=$game_troop.members[row[1]]
      raise 'Reverse enemy roster mismatch' unless enemy && enemy.enemy_id==row[0]
      setup_mirror_battler(enemy,row,snap[:icons] && snap[:icons][['E',row[0],row[1]]])
    end
    @seq=snap[:seq]
  end
  def setup_native_command(actor,state)
    close_native_command
    @native_command=Window_ActorCommand.new
    @native_command.set_handler(:attack,method(:on_native_attack))
    @native_command.set_handler(:guard,method(:on_native_guard))
    @native_command.set_handler(:skill,method(:on_native_skill))
    @native_command.set_handler(:item,method(:on_native_item))
    @native_command.set_handler(:cancel,method(:on_native_menu_cancel))
    @native_command.set_handler(:escape,method(:on_native_escape))
    @native_command.setup(actor)
    if state[:choices].include?(['escape',0,-1]) && !@native_command.instance_variable_get(:@list).any?{|e|e[:symbol]==:escape}
      @native_command.add_command(Vocab.escape,:escape,true)
      @native_command.create_contents
    end
    # The game's custom actor command mode computes its own x/y.
    # Preserve that position; the default bottom alignment is only a fallback.
    if defined?(BattleCommand_Custom::ACTOR_MODE) && BattleCommand_Custom::ACTOR_MODE>=2 && @native_command.respond_to?(:set_position,true)
      @native_command.send(:set_position)
    else
      @native_command.x=0
      @native_command.y=Graphics.height-@native_command.height
    end
    BS2CoopReversePreview.log('NATIVE_LAYOUT',@native_command.x,@native_command.y,@native_command.width,@native_command.height)
    options=state[:choices]
    attack=actor.attack_skill_id
    list=@native_command.instance_variable_get(:@list)
    list.each do |entry|
      skill_group=entry[:symbol]==:skill && options.any?{|v| v[0]=='skill' && v[1]!=attack && v[1]!=actor.guard_skill_id && $data_skills[v[1]] && $data_skills[v[1]].stype_id==entry[:ext]}
      entry[:enabled]=(entry[:symbol]==:attack && options.any?{|v|v[0]=='skill' && v[1]==attack}) ||
        (entry[:symbol]==:guard && options.include?(['skill',actor.guard_skill_id,-1])) || skill_group ||
        (entry[:symbol]==:item && options.any?{|v|v[0]=='item' && (state[:item_counts]||{})[v[1]].to_i>0}) ||
        (entry[:symbol]==:escape && options.include?(['escape',0,-1]))
    end
    @native_command.contents.clear
    @native_command.draw_all_items
    attack_index=list.index{|entry|entry[:symbol]==:attack && entry[:enabled]}
    @native_command.select(attack_index || 0)
    @native_input_request=state[:id]
    @native_input_state=state
    @native_input_actor=actor
    BS2CoopReversePreview.log('NATIVE_COMMAND_OPEN',actor.id,state[:id],!attack_index.nil?)
  rescue StandardError => e
    BS2CoopReversePreview.log('NATIVE_COMMAND_ERROR',e.class,e.message)
    close_native_command
  end
  def close_native_command
    close_native_skill
    close_native_item
    if @native_actor_window && !@native_actor_window.disposed?
      @native_actor_window.dispose
    end
    @native_actor_window=nil
    if @native_enemy_window && !@native_enemy_window.disposed?
      @native_enemy_window.dispose
    end
    @native_enemy_window=nil
    if @native_info_viewport && !@native_info_viewport.disposed?
      @native_info_viewport.dispose
    end
    @native_info_viewport=nil
    if @native_command && !@native_command.disposed?
      @native_command.dispose
    end
    @native_command=nil
    @native_input_request=nil
    @native_input_state=nil
    @native_input_actor=nil
  rescue StandardError
    @native_command=nil
  end
  def update_spectator_notice(snap)
    meta=snap && snap[:participation]
    row=meta && snap[:actors].find{|a|a[0]==meta[:host]}
    return unless row
    if row[2]==0
      @native_deferred=nil
      close_native_command if @native_command || @native_input_request
      unless @spectator_notice
        @spectator_notice=Sprite.new
        b=Bitmap.new([Graphics.width-16,280].min,28)
        @spectator_notice.bitmap=b;@spectator_notice.x=8;@spectator_notice.y=8;@spectator_notice.z=500
        b.fill_rect(0,0,b.width,b.height,Color.new(0,0,0,185));b.font.size=16
        b.draw_text(0,0,b.width,b.height,'Spectating - wait for revival',1)
        BS2CoopReversePreview.log('REVERSE_HOST_SPECTATING',meta[:host])
      end
    elsif @spectator_notice
      dispose_spectator_notice
      BS2CoopReversePreview.log('REVERSE_HOST_SPECTATING_END',meta[:host])
    end
  end
  def dispose_spectator_notice
    if @spectator_notice && !@spectator_notice.disposed?
      @spectator_notice.bitmap.dispose if @spectator_notice.bitmap && !@spectator_notice.bitmap.disposed?
      @spectator_notice.dispose
    end
    @spectator_notice=nil
  end
  def update_native_command
    return unless defined?(BS2CoopReverseInput)
    receipt=BS2CoopReverseInput.receipt
    BS2CoopReverseWire.reconcile_item_choice
    @native_input_request=nil if receipt=='rejected'
    state=BS2CoopReverseInput.read_state
    if !state || state[:phase]!='waiting' || state[:paused]
      close_native_command if @native_command
      return
    end
    actor=$game_actors[@authority_to_local[state[:actor]]] if @authority_to_local[state[:actor]]
    unless !@spectator_notice && actor && actor.alive? && actor.hp>0 && $game_party.battle_members.include?(actor)
      close_native_command if @native_command
      return
    end
    if @native_input_request!=state[:id]
      setup_native_command(actor,state) unless BS2CoopReverseWire.pending?
    elsif @native_input_state
      # Exact generation must accompany every input; unchanged options may
      # update their observation sequence without resetting selection.
      if [:lease,:offer,:id,:actor,:choices,:item_counts].all?{|k| @native_input_state[k]==state[k]}
        @native_input_state=state
      else
        setup_native_command(actor,state) unless BS2CoopReverseWire.pending?
      end
    elsif BS2CoopReverseWire.reconcile_waiting_choice(state)
      setup_native_command(actor,state)
    end
  end
  def on_native_guard
    return unless @native_input_state && @native_input_actor
    choice=['skill',@native_input_actor.guard_skill_id,-1]
    if @native_input_state[:choices].include?(choice) && BS2CoopReverseInput.send_choice(@native_input_state,choice)
      BS2CoopReversePreview.log('NATIVE_GUARD_SENT',@native_input_actor.id,choice[1])
      @native_deferred=[:close,@native_input_request]
    else
      @native_command.activate
    end
  rescue StandardError => e
    BS2CoopReversePreview.log('NATIVE_GUARD_ERROR',e.class,e.message)
    @native_command.activate if @native_command
  end
  def close_native_skill
    [@native_skill_window,@native_skill_help,@native_skill_viewport].each do |o|
      o.dispose if o && !o.disposed?
    end
    @native_skill_window=nil
    @native_skill_help=nil
    @native_skill_viewport=nil
  rescue StandardError
    @native_skill_window=nil
    @native_skill_help=nil
    @native_skill_viewport=nil
  end
  def close_native_item
    [@native_item_window,@native_item_help,@native_item_viewport].each do |o|
      o.dispose if o && !o.disposed?
    end
    @native_item_window=nil
    @native_item_help=nil
    @native_item_viewport=nil
  rescue StandardError
    @native_item_window=nil
    @native_item_help=nil
    @native_item_viewport=nil
  end
  def on_native_item
    return unless @native_input_state && @native_input_actor
    close_native_item
    counts=@native_input_state[:item_counts]||{}
    ids=@native_input_state[:choices].select{|v|v[0]=='item' && counts[v[1]].to_i>0}.map{|v|v[1]}.uniq
    ids=ids.select{|id|$data_items[id]}
    return @native_command.activate if ids.empty?
    # This party exists only in the isolated native battle mirror.
    # Display the actual guest bag quantities, never host inventory.
    $game_party.instance_variable_set(:@items,ids.inject({}){|h,id|h[id]=counts[id];h})
    @native_item_help=Window_Help.new
    @native_item_viewport=Viewport.new(0,@status_window.y,Graphics.width,@status_window.height)
    @native_item_window=Window_BattleItem.new(@native_item_help,@native_item_viewport)
    @native_item_window.instance_variable_set(:@bs2_allowed_ids,ids)
    singleton=class << @native_item_window;self;end
    singleton.class_eval do
      define_method(:enable?){|item|item && @bs2_allowed_ids.include?(item.id)}
      define_method(:include?){|item|item && @bs2_allowed_ids.include?(item.id)}
      define_method(:make_item_list){@data=@bs2_allowed_ids.map{|id|$data_items[id]}.compact}
    end
    @native_item_window.refresh
    @native_item_window.set_handler(:ok,method(:on_native_item_ok))
    @native_item_window.set_handler(:cancel,method(:on_native_item_cancel))
    @native_command.deactivate
    @native_item_window.show.activate
    BS2CoopReversePreview.log('NATIVE_ITEM_WINDOW',ids.map{|id|[id,counts[id]].join(':')}.join(','))
  rescue StandardError=>e
    BS2CoopReversePreview.log('NATIVE_ITEM_ERROR',e.class,e.message)
    close_native_item
    @native_command.activate if @native_command
  end
  def on_native_item_ok
    item=@native_item_window.item
    return @native_item_window.activate unless item
    choices=@native_input_state[:choices].select{|v|v[0]=='item' && v[1]==item.id}
    return @native_item_window.activate if choices.empty?
    if choices.include?(['item',item.id,-1])
      if BS2CoopReverseInput.send_choice(@native_input_state,['item',item.id,-1])
        BS2CoopReversePreview.log('NATIVE_ITEM_SENT',@native_input_actor.id,item.id,-1)
        @native_deferred=[:close,@native_input_request]
      else
        @native_item_window.activate
      end
    else
      @native_selected_skill=item.id
      @native_selected_kind='item'
      @native_item_window.hide.deactivate
      @native_item_help.hide
      [7,9].include?(item.scope) ? open_native_actor : open_native_enemy
    end
  rescue StandardError=>e
    BS2CoopReversePreview.log('NATIVE_ITEM_ERROR',e.class,e.message)
    @native_item_window.activate if @native_item_window
  end
  def on_native_item_cancel
    @native_deferred=[:item_cancel,nil]
  end
  def on_native_skill
    return unless @native_input_state && @native_input_actor
    close_native_skill
    stype=@native_command.current_ext
    ids=@native_input_state[:choices].select{|v|v[0]=='skill' && v[1]!=@native_input_actor.attack_skill_id && v[1]!=@native_input_actor.guard_skill_id}.map{|v|v[1]}.uniq
    ids=ids.select{|id|$data_skills[id] && $data_skills[id].stype_id==stype}
    return @native_command.activate if ids.empty?
    @native_skill_help=Window_Help.new
    @native_skill_viewport=Viewport.new(0,@status_window.y,Graphics.width,@status_window.height)
    @native_skill_window=Window_BattleSkill.new(@native_skill_help,@native_skill_viewport)
    # Native menu and drawing; only host-offered actions enabled.
    @native_skill_window.instance_variable_set(:@bs2_allowed_ids,ids)
    singleton=class << @native_skill_window;self;end
    singleton.class_eval do
      define_method(:enable?){|item| item && @bs2_allowed_ids.include?(item.id)}
      define_method(:include?){|item| item && @bs2_allowed_ids.include?(item.id)}
      # The mirror actor's learned skills are not the authoritative actor's
      # full progression. Use the already validated host offer for UI only.
      define_method(:make_item_list){@data=@bs2_allowed_ids.map{|id|$data_skills[id]}.compact}
    end
    @native_skill_window.actor=@native_input_actor
    @native_skill_window.stype_id=stype
    @native_skill_window.refresh
    @native_skill_window.set_handler(:ok,method(:on_native_skill_ok))
    @native_skill_window.set_handler(:cancel,method(:on_native_skill_cancel))
    @native_command.deactivate
    @native_skill_window.show.activate
    BS2CoopReversePreview.log('NATIVE_SKILL_WINDOW',stype,ids.join(','))
  rescue StandardError=>e
    BS2CoopReversePreview.log('NATIVE_SKILL_ERROR',e.class,e.message)
    close_native_skill
    @native_command.activate if @native_command
  end
  def on_native_skill_ok
    item=@native_skill_window.item
    return @native_skill_window.activate unless item
    choices=@native_input_state[:choices].select{|v|v[0]=='skill' && v[1]==item.id}
    return @native_skill_window.activate if choices.empty?
    if choices.include?(['skill',item.id,-1])
      if BS2CoopReverseInput.send_choice(@native_input_state,['skill',item.id,-1])
        BS2CoopReversePreview.log('NATIVE_SKILL_SENT',@native_input_actor.id,item.id,-1)
        @native_deferred=[:close,@native_input_request]
      else
        @native_skill_window.activate
      end
    else
      @native_selected_skill=item.id
      @native_selected_kind='skill'
      @native_skill_window.hide.deactivate
      @native_skill_help.hide
      if [7,9].include?(item.scope)
        open_native_actor
      else
        open_native_enemy
      end
    end
  rescue StandardError=>e
    BS2CoopReversePreview.log('NATIVE_SKILL_ERROR',e.class,e.message)
    @native_skill_window.activate if @native_skill_window
  end
  def on_native_skill_cancel
    @native_deferred=[:skill_cancel,nil]
  end
  def on_native_attack
    @native_selected_skill=@native_input_actor.attack_skill_id if @native_input_actor
    @native_selected_kind='skill'
    open_native_enemy
  end
  def open_native_enemy
    return unless @native_input_state && @native_input_actor
    @native_info_viewport=Viewport.new(0,@status_window.y,Graphics.width,@status_window.height)
    @native_enemy_window=Window_BattleEnemy.new(@native_info_viewport)
    @native_enemy_window.set_handler(:ok,method(:on_native_enemy_ok))
    @native_enemy_window.set_handler(:cancel,method(:on_native_enemy_cancel))
    @native_command.deactivate
    @native_enemy_window.show.activate
    BS2CoopReversePreview.log('NATIVE_ATTACK_TARGET')
  rescue StandardError => e
    BS2CoopReversePreview.log('NATIVE_TARGET_ERROR',e.class,e.message)
    @native_command.activate if @native_command
  end
  def open_native_actor
    @native_info_viewport=Viewport.new(0,@status_window.y,Graphics.width,@status_window.height)
    @native_actor_window=Window_BattleActor.new(@native_info_viewport)
    @native_actor_window.set_handler(:ok,method(:on_native_actor_ok))
    @native_actor_window.set_handler(:cancel,method(:on_native_actor_cancel))
    @native_command.deactivate
    @native_actor_window.show.activate
    BS2CoopReversePreview.log('NATIVE_ALLY_TARGET',@native_selected_skill)
  rescue StandardError=>e
    BS2CoopReversePreview.log('NATIVE_TARGET_ERROR',e.class,e.message)
    @native_skill_window.show.activate if @native_skill_window
  end
  def on_native_actor_ok
    index=@native_actor_window.index
    choice=[@native_selected_kind||'skill',@native_selected_skill,index]
    if @native_input_state[:choices].include?(choice) && BS2CoopReverseInput.send_choice(@native_input_state,choice)
      BS2CoopReversePreview.log(@native_selected_kind=='item' ? 'NATIVE_ITEM_SENT' : 'NATIVE_ALLY_SKILL_SENT',@native_input_actor.id,@native_selected_skill,index)
      @native_deferred=[:close,@native_input_request]
    else
      @native_actor_window.activate
    end
  rescue StandardError=>e
    BS2CoopReversePreview.log('NATIVE_CHOICE_ERROR',e.class,e.message)
    @native_actor_window.activate if @native_actor_window
  end
  def on_native_actor_cancel
    @native_deferred=[:actor_cancel,nil]
  end
  def finish_native_actor_cancel
    @native_actor_window.dispose if @native_actor_window && !@native_actor_window.disposed?
    @native_actor_window=nil
    @native_info_viewport.dispose if @native_info_viewport && !@native_info_viewport.disposed?
    @native_info_viewport=nil
    if @native_item_window
      @native_item_help.show if @native_item_help
      @native_item_window.show.activate
    else
      @native_skill_help.show if @native_skill_help
      @native_skill_window.show.activate if @native_skill_window
    end
  end
  def on_native_enemy_ok
    enemy=@native_enemy_window.enemy
    skill=@native_selected_skill || @native_input_actor.attack_skill_id
    choice=[@native_selected_kind||'skill',skill,enemy.index]
    if @native_input_state[:choices].include?(choice) && BS2CoopReverseInput.send_choice(@native_input_state,choice)
      marker=@native_selected_kind=='item' ? 'NATIVE_ITEM_SENT' : (skill==@native_input_actor.attack_skill_id ? 'NATIVE_CHOICE_SENT' : 'NATIVE_SKILL_SENT')
      BS2CoopReversePreview.log(marker,@native_input_actor.id,skill,enemy.index)
      @native_deferred=[:close,@native_input_request]
    else
      @native_enemy_window.activate
    end
  rescue StandardError => e
    BS2CoopReversePreview.log('NATIVE_CHOICE_ERROR',e.class,e.message)
    @native_enemy_window.activate if @native_enemy_window
  end
  def on_native_enemy_cancel
    @native_deferred=[:enemy_cancel,nil]
  end
  def finish_native_enemy_cancel
    if @native_enemy_window && !@native_enemy_window.disposed?
      @native_enemy_window.dispose
    end
    @native_enemy_window=nil
    if @native_info_viewport && !@native_info_viewport.disposed?
      @native_info_viewport.dispose
    end
    @native_info_viewport=nil
    if @native_item_window
      @native_item_help.show
      @native_item_window.show.activate
    elsif @native_skill_window
      @native_skill_help.show
      @native_skill_window.show.activate
    else
      @native_command.activate if @native_command
    end
  end
  def on_native_escape
    choice=['escape',0,-1]
    if @native_input_state && @native_input_state[:choices].include?(choice) && BS2CoopReverseInput.send_choice(@native_input_state,choice)
      BS2CoopReversePreview.log('NATIVE_ESCAPE_SENT',@native_input_actor.id)
      @native_deferred=[:close,@native_input_request]
    else
      @native_command.activate if @native_command
    end
  end
  def on_native_menu_cancel
    @native_command.activate if @native_command
  end
  def apply_native_deferred
    return unless @native_deferred
    kind,rid=@native_deferred
    @native_deferred=nil
    if kind==:close
      close_native_command
      @native_input_request=rid
    elsif kind==:skill_cancel
      close_native_skill
      @native_command.activate if @native_command
    elsif kind==:enemy_cancel
      finish_native_enemy_cancel
    elsif kind==:actor_cancel
      finish_native_actor_cancel
    elsif kind==:item_cancel
      close_native_item
      @native_command.activate if @native_command
    end
  end
  def capture_map_audio
    @saved_map_bgm=RPG::BGM.last.dup if RPG::BGM.last
    @saved_map_bgs=RPG::BGS.last.dup if RPG::BGS.last
    @played_battle_audio=false;@last_bgm_cue=nil
  end
  def apply_battle_audio(snap)
    cue=snap[:bgm]
    unless cue
      b=$game_system.battle_bgm
      cue=[b.name,b.volume,b.pitch] if b
    end
    return if !cue || cue==@last_bgm_cue
    @last_bgm_cue=cue
    RPG::BGM.new(*cue).play
    RPG::BGS.stop
    @played_battle_audio=true
    BS2CoopReversePreview.log('LOCAL_BATTLE_AUDIO',cue[1],cue[2])
  rescue StandardError=>e
    BS2CoopReversePreview.log('LOCAL_BATTLE_AUDIO_ERROR',e.class,e.message)
  end
  def restore_map_audio
    return unless @played_battle_audio
    @saved_map_bgm.replay if @saved_map_bgm
    @saved_map_bgs.replay if @saved_map_bgs
    @played_battle_audio=false
    BS2CoopReversePreview.log('LOCAL_MAP_AUDIO_RESTORED')
  rescue StandardError=>e
    BS2CoopReversePreview.log('LOCAL_AUDIO_RESTORE_ERROR',e.class,e.message)
  end
  def update_escape_notice(snap)
    es=snap[:escape]
    if es && es[0]!=@escape_notice_seq && !es[2]
      @escape_notice_seq=es[0]
      unless @escape_notice
        @escape_notice=Sprite.new;@escape_notice.bitmap=Bitmap.new(220,28);@escape_notice.z=500
        @escape_notice.x=(Graphics.width-220)/2;@escape_notice.y=8
      end
      bitmap=@escape_notice.bitmap;bitmap.clear;bitmap.fill_rect(0,0,220,28,Color.new(0,0,0,185))
      bitmap.font.name=['Arial','VL Gothic'];bitmap.font.size=17;bitmap.font.color=Color.new(255,180,180)
      bitmap.draw_text(0,0,220,28,'Escape failed',1);@escape_notice_frames=120;@escape_notice.visible=true
    end
    if @escape_notice && @escape_notice_frames
      @escape_notice_frames-=1;@escape_notice.visible=false if @escape_notice_frames<=0
    end
  end
  def update
    # Process death before Window_Selectable can run another input callback.
    update_spectator_notice(BS2CoopReversePreview.snapshot) if @swapped
    super
    # Window_Selectable may still update its help after invoking a handler.
    # Never dispose a window during its own callback.
    apply_native_deferred
    snap=BS2CoopReversePreview.snapshot
    unless snap && @swapped && snap[:troop]==@snapshot[:troop] && snap[:lease]==@snapshot[:lease] && snap[:offer]==@snapshot[:offer]
      @missing_since ||= Time.now
      if !@swapped || BS2CoopReversePreview.explicit_battle_end? || Time.now-@missing_since>3
        SceneManager.return
      end
      return
    end
    @missing_since=nil
    if Input.trigger?(:B) && !@snapshot[:participation] && !@native_command && !@native_enemy_window
      SceneManager.return
      return
    end
    update_escape_notice(snap)
    apply_battle_audio(snap)
    if @seq!=snap[:seq]
      apply_snapshot(snap)
      @status_window.refresh if @status_window
      BS2CoopReversePreview.log('NATIVE_STATS',@seq)
    end
    @spriteset.update if @spriteset
    update_native_command
  rescue StandardError => e
    BS2CoopReversePreview.log('NATIVE_UPDATE_ERROR',e.class,e.message)
    SceneManager.return
  end
  def restore_world
    return true unless @swapped
    $game_switches=@old_switches
    $game_variables=@old_variables
    $game_self_switches=@old_self_switches
    $game_system=@old_system
    $game_map=@old_map
    $game_player=@old_player
    $game_message=@old_message
    $game_party=@old_party
    $game_troop=@old_troop
    $game_actors=@old_actors
    $game_temp=@old_temp
    @created.each{|id| $data_actors[id]=nil}
    $data_actors.pop while $data_actors.length>@old_actor_length && $data_actors[-1].nil?
    @swapped=false
    BS2CoopReversePreview.active=false
    true
  rescue StandardError => e
    BS2CoopReversePreview.log('RESTORE_ERROR',e.class,e.message)
    false
  end
  def cleanup_visual
    dispose_spectator_notice
    restore_map_audio
    if @escape_notice && !@escape_notice.disposed?
      @escape_notice.bitmap.dispose if @escape_notice.bitmap && !@escape_notice.bitmap.disposed?
      @escape_notice.dispose
    end
    @escape_notice=nil
    close_native_command
    @spriteset.dispose if @spriteset
    @spriteset=nil
    if @status_window && !@status_window.disposed?
      @status_window.dispose
    end
    @status_window=nil
  rescue StandardError => e
    BS2CoopReversePreview.log('DISPOSE_ERROR',e.class,e.message)
  end
  def terminate
    begin
      cleanup_visual
      super
    ensure
      if restore_world
        BS2CoopReversePreview.active=false
        BS2CoopReversePreview.log('NATIVE_VIEW_CLOSED')
      else
        # The real map must stay held if its restoration failed.
        BS2CoopReversePreview.active=true
        BS2CoopReversePreview.log('NATIVE_VIEW_RESTORE_HELD')
      end
    end
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update)
  class Scene_Map
    # Match the native map-to-battle visual transition without invoking
    # BattleManager (the authoritative battle exists in the other client).
    alias_method :bs2_native_preview_orig_pre_terminate,:pre_terminate
    def pre_terminate
      bs2_native_preview_orig_pre_terminate
      return unless SceneManager.scene_is?(Scene_CoopReverseHostPreview)
      begin
        Graphics.update
        Graphics.freeze
        @spriteset.dispose_characters if @spriteset
        Sound.play_battle_start
      rescue StandardError=>e
        BS2CoopReversePreview.log('NATIVE_ENTRY_PREP_ERROR',e.class,e.message)
      end
    end
    alias_method :bs2_native_preview_orig_map_terminate,:terminate
    def terminate
      entering=SceneManager.scene_is?(Scene_CoopReverseHostPreview)
      bs2_native_preview_orig_map_terminate
      return unless entering
      begin
        perform_battle_transition
        BS2CoopReversePreview.log('NATIVE_ENTRY_TRANSITION')
      rescue StandardError=>e
        BS2CoopReversePreview.log('NATIVE_ENTRY_TRANSITION_ERROR',e.class,e.message)
        Graphics.freeze
      end
    end
    alias_method :bs2_native_preview_orig_update,:update
    def update(*args,&block)
      result=bs2_native_preview_orig_update(*args,&block)
      @bs2_reverse_view_ticks=(@bs2_reverse_view_ticks||0)+1
      BS2CoopReversePreview.enter if @bs2_reverse_view_ticks%6==1
      result
    end
  end
end
if defined?(DataManager)
  singleton=class << DataManager;self;end
  [:save_game,:save_game_without_rescue].each do |method|
    original=('bs2_native_preview_orig_'+method.to_s).to_sym
    if DataManager.respond_to?(method)
      singleton.class_eval do
        alias_method original,method
        define_method(method) do |*args,&block|
          return false if BS2CoopReversePreview.active?
          send(original,*args,&block)
        end
      end
    end
  end
end
BS2CoopReversePreview.log('HOOK installed')
end
