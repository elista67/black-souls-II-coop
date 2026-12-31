# encoding: UTF-8
# Experimental read-only guest battle preview, using local native RGSS3 spriteset
# and status window. No BattleManager start, AI, damage, battle events, or saves.
module BS2CoopNativePreview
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
  def self.read_file(name,magic)
    path=File.join(IPC,name)
    return nil if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f| f.read(4097)}
    return nil unless raw && raw.bytesize<=4096 && raw[-1,1]=="\n"
    rows=raw.split("\n")
    h=rows.shift.to_s.split("\t")
    return nil unless h[0]==magic && h[1]=='online' && h[2]=='2'
    [h,rows]
  rescue IOError,SystemCallError
    nil
  end
  def self.explicit_battle_end?
    obs=read_file('battle-observation.tsv','BS2OBS1')
    return false unless obs && obs[0].length==8
    return true if obs[0][4]!='active'
    row=obs[1].find{|r|r.start_with?("P\t")}
    row && row.split("\t")[4].to_i==0
  end
  def self.reviewed_t4_database?
    db=$data_troops[4]
    return false unless db && $data_enemies[5] && $data_enemies[7] &&
      db.members.map{|m|[m.enemy_id,m.hidden]}==[[5,false]] && db.pages.length==2
    p0,p1=db.pages;c0=p0.condition;c1=p1.condition
    return false unless p0.span==1 && c0.turn_ending && !c0.turn_valid &&
      !c0.enemy_valid && !c0.actor_valid && !c0.switch_valid
    return false unless p1.span==0 && c1.turn_valid && c1.turn_a==0 && c1.turn_b==0 &&
      !c1.turn_ending && !c1.enemy_valid && !c1.actor_valid && !c1.switch_valid
    exact=[[111,0,[5,0,1,44]],[336,1,[0,7]],[0,1,[]],[411,0,[]],
           [336,1,[0,5]],[0,1,[]],[412,0,[]],[0,0,[]]]
    return false unless p0.list.map{|cmd|[cmd.code,cmd.indent,cmd.parameters]}==exact
    # Match the entire numeric turn-zero contract, treating only native
    # opaque dialogue/face content as local strings. No text is replicated.
    p1_numeric=p1.list.map do |cmd|
      args=cmd.parameters.dup
      if [101,401].include?(cmd.code)
        return false unless args[0].is_a?(String)
        args[0]=:opaque
      end
      [cmd.code,cmd.indent,args]
    end
    return false unless p1_numeric==
      [[111,0,[0,6,0]],[101,1,[:opaque,0,1,2]],[401,1,[:opaque]],
       [117,1,[50]],[337,1,[0,218]],[230,1,[15]],[331,1,[0,1,1,13,true]],
       [121,1,[6,6,1]],[0,1,[]],[411,0,[]],[0,1,[]],[412,0,[]],[0,0,[]]]
    enemy_contract=[5,7].all? do |id|
      e=$data_enemies[id]
      e.id==id && e.params==[800,50,75,20,6,15,40,8] && e.exp==0 && e.gold==338 &&
        e.battler_hue==0 && e.actions.map{|a|[a.skill_id,a.rating,a.condition_type,a.condition_param1,a.condition_param2]}==[[57,5,0,0,0]] &&
        e.drop_items.map{|d|[d.kind,d.data_id,d.denominator]}==[[1,13,5],[1,3,1],[0,1,1]]
    end
    return false unless enemy_contract
    skill=$data_skills[57];state=$data_states[44];common=$data_common_events[44]
    skill && state && common && $data_enemies[5].battler_name!=$data_enemies[7].battler_name &&
      [skill.id,skill.scope,skill.hit_type,skill.success_rate,skill.mp_cost,skill.tp_cost,skill.repeats]==[57,1,1,100,0,0,1] &&
      skill.effects.map{|e|[e.code,e.data_id]}==[[21,0],[44,44]] &&
      common.list.map{|cmd|[cmd.code,cmd.indent,cmd.parameters]}==[[333,0,[-1,0,44]],[0,0,[]]] &&
      [state.restriction,state.auto_removal_timing,state.min_turns,state.max_turns,state.remove_at_battle_end,state.remove_by_damage,state.remove_by_walking]==[4,1,2,3,true,false,false]
  rescue StandardError
    false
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
    obs=read_file('battle-observation.tsv','BS2OBS1')
    stats=read_file('battle-stats.tsv','BS2STATS1')
    return nil unless obs && stats && obs[0].length==8 && obs[0][4]=='active' && stats[0].length==4 && stats[0][3]==obs[0][3]
    troop=obs[0][5].to_i
    return nil unless troop>0 && $data_troops[troop]
    actors=[];enemies=[]
    stats[1].each do |row|
      f=row.split("\t")
      next unless f.length==9 && ['A','E'].include?(f[0]) && f[1..-1].all?{|v|v=~/\A[0-9]{1,9}\z/}
      vals=f[1..-1].map{|v|v.to_i}
      next unless vals[0]>0 && vals[3]>0 && vals[2]<=vals[3] && vals[4]<=vals[5] && vals[6]<=100 && vals[7]<=1000
      (f[0]=='A' ? actors : enemies) << vals
    end
    return nil if actors.empty? || actors.length>4 || enemies.empty? || enemies.length>8
    loc=obs[1].find{|row|row.start_with?('P' + "\t")}
    meta=nil
    if loc
      v=loc.split("\t");return nil unless v.length==5 && v[1..-1].all?{|x|x=~/\A[0-9]{1,6}\z/}
      map,x,y,id=v[1..-1].map{|x|x.to_i}
      return nil unless id>0 && actors.any?{|a|a[0]==id}
      meta={:map=>map,:x=>x,:y=>y,:guest=>id}
    end
    transform=nil
    transform_rows=obs[1].select{|row|row.start_with?("T\t")}
    unless transform_rows.empty?
      return nil unless transform_rows.length==1
      t=transform_rows[0].split("\t")
      return nil unless t.length==6 && t[1..-1].all?{|v|v=~/\A[0-9]{1,16}\z/}
      event_id,battle_seq,roster_seq,index,enemy_id=t[1..-1].map{|v|v.to_i}
      return nil unless troop==4 && meta && [[51,16],[53,19]].include?([meta[:map],event_id]) &&
        (1..obs[0][3].to_i).include?(roster_seq) && (1..roster_seq).include?(battle_seq) &&
        index==0 && [5,7].include?(enemy_id) &&
        stats[1].count{|row|row.start_with?("E\t")}==1 &&
        enemies.map{|row|[row[0],row[1]]}==[[enemy_id,0]] && reviewed_t4_database?
      transform={:event_id=>event_id,:battle_seq=>battle_seq,:seq=>roster_seq,:index=>index,:enemy_id=>enemy_id}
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
    {:seq=>obs[0][3].to_i,:troop=>troop,:actors=>actors,:enemies=>enemies,:icons=>status_icons(stats[1],actors,enemies),:participation=>meta,:escape=>escape,:bgm=>cue,:transform=>transform}
  end
  def self.guest_input_alive?(id,roster_seq=nil)
    snap=snapshot;meta=snap && snap[:participation];marker=snap && snap[:transform]
    row=snap && snap[:actors].find{|a|a[0]==id}
    !!(row && row[2]>0 && (!meta || meta[:guest]==id) &&
      (marker ? roster_seq==marker[:seq] : roster_seq.nil?))
  end
  def self.enter(auto=false)
    return if defined?(BS2CoopSolo) && BS2CoopSolo.guest_busy?
    snap=snapshot
    return if @active || !snap || !$game_party || !$game_player || $game_message.busy? || $game_map.interpreter.running?
    meta=snap[:participation]
    return if auto && !meta
    return if meta && ($game_map.map_id!=meta[:map] || !defined?(BS2Progress) || !BS2Progress.saving_blocked?)
    @active=true
    SceneManager.call(Scene_CoopGuestPreview)
  rescue StandardError => e
    @active=false
    log('ENTER_ERROR',e.class,e.message)
  end
end

class Scene_CoopGuestPreview < Scene_Base
  def start
    super
    @swapped=false
    capture_map_audio
    @created=[]
    @seq=-1
    @t4_marker=nil
    @snapshot=BS2CoopNativePreview.snapshot
    raise 'No active remote battle snapshot' unless @snapshot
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
    host_profile=profiles[1]
    guest_profile=profiles[2]
    template=@snapshot[:actors].map{|a|a[0]}.find{|id|$data_actors[id]}
    raise 'Missing local actor template' unless template
    ids=[]
    @snapshot[:actors].sort_by{|a|a[1]}.each do |row|
      id=row[0]
      if !$data_actors[id]
        guest_template=guest_profile && $data_actors[guest_profile[:actor]] ? guest_profile[:actor] : template
        copy=Marshal.load(Marshal.dump($data_actors[guest_template]))
        if guest_profile && $data_classes[guest_profile[:class_id]]
          copy.class_id=guest_profile[:class_id]
          copy.initial_level=[[guest_profile[:level],1].max,copy.max_level].min
        end
        copy.id=id;copy.name='Co-op Guest'
        $data_actors[id]=copy
        @created << id
      end
      actor=$game_actors[id]
      raise 'Cannot create preview actor' unless actor
      if actor.respond_to?(:name=)
        profile=@created.include?(id) ? guest_profile : (host_profile && host_profile[:actor]==id ? host_profile : nil)
        fallback=@created.include?(id) ? 'Co-op Guest' : 'Host'
        actor.name=profile && !profile[:name].empty? ? profile[:name] : fallback
      end
      setup_mirror_battler(actor,row)
      ids << id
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
    BS2CoopNativePreview.log('NATIVE_VIEW_OPEN',@snapshot[:troop],ids.join(','))
  rescue StandardError => e
    BS2CoopNativePreview.log('NATIVE_VIEW_ERROR',e.class,e.message)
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
  def apply_t4_transform(snap)
    proof=snap[:transform]
    raise 'Missing native transform proof' if @t4_marker && !proof
    return unless proof
    raise 'Unreviewed native transform marker' unless snap[:troop]==4 && snap[:participation] &&
      [[51,16],[53,19]].include?([snap[:participation][:map],proof[:event_id]]) &&
      proof[:index]==0 && [5,7].include?(proof[:enemy_id]) &&
      BS2CoopNativePreview.reviewed_t4_database? && $game_troop.members.length==1 &&
      snap[:enemies].map{|row|[row[0],row[1]]}==[[proof[:enemy_id],0]]
    if @t4_marker
      raise 'Stale or changed native transform proof' if @t4_marker[:event_id]!=proof[:event_id] ||
        @t4_marker[:battle_seq]!=proof[:battle_seq] || proof[:seq]<@t4_marker[:seq] ||
        (proof[:seq]==@t4_marker[:seq] && proof[:enemy_id]!=@t4_marker[:enemy_id])
    end
    enemy=$game_troop.members[0]
    raise 'Unreviewed local mirror enemy' unless enemy && enemy.index==0 && [5,7].include?(enemy.enemy_id)
    if enemy.enemy_id!=proof[:enemy_id]
      raise 'Transform already applied or stale' if @t4_marker && proof[:seq]<=@t4_marker[:seq]
      # Exactly the real native method on the same isolated mirror object.
      # Native Sprite_Battler notices the changed battler_name/hue on update.
      # Never rebuild the troop, heal it, or execute a guest troop script.
      before=enemy.enemy_id
      # In the original method make_actions runs only when actions exist.
      # The passive mirror must never invoke AI while switching its sprite.
      actions=enemy.instance_variable_get(:@actions)
      raise 'Unexpected mirror enemy actions' unless actions.is_a?(Array) && actions.empty?
      enemy.transform(proof[:enemy_id])
      raise 'Native mirror transform failed' unless enemy.enemy_id==proof[:enemy_id] &&
        $game_troop.members[0].equal?(enemy) && enemy.instance_variable_get(:@actions).empty?
      BS2CoopNativePreview.log('T4_MIRROR_TRANSFORM',before,enemy.enemy_id,proof[:seq])
    end
    @t4_marker=proof.dup
  end
  def apply_snapshot(snap)
    apply_t4_transform(snap)
    ids=snap[:actors].map{|a|a[0]}
    if snap[:participation]
      $game_party.all_members.map{|a|a.id}.each{|id|$game_party.remove_actor(id) unless ids.include?(id)}
      ids.each do |id|
        next if $game_party.all_members.any?{|a|a.id==id}
        raise 'Missing joining actor database definition' unless $data_actors[id]
        $game_party.add_actor(id)
      end
      $game_party.instance_variable_set(:@actors,snap[:actors].sort_by{|a|a[1]}.map{|a|a[0]})
    end
    snap[:actors].each do |row|
      actor=$game_actors[row[0]]
      raise 'Actor roster changed' unless actor && $game_party.battle_members.include?(actor)
      setup_mirror_battler(actor,row,snap[:icons] && snap[:icons][['A',row[0],row[1]]])
    end
    snap[:enemies].each do |row|
      enemy=$game_troop.members[row[1]]
      raise 'Enemy roster mismatch' unless enemy && enemy.enemy_id==row[0]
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
    BS2CoopNativePreview.log('NATIVE_LAYOUT',@native_command.x,@native_command.y,@native_command.width,@native_command.height)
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
    BS2CoopNativePreview.log('NATIVE_COMMAND_OPEN',actor.id,state[:id],!attack_index.nil?)
  rescue StandardError => e
    BS2CoopNativePreview.log('NATIVE_COMMAND_ERROR',e.class,e.message)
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
    row=meta && snap[:actors].find{|a|a[0]==meta[:guest]}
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
        BS2CoopNativePreview.log('GUEST_SPECTATING',meta[:guest])
      end
    elsif @spectator_notice
      dispose_spectator_notice
      BS2CoopNativePreview.log('GUEST_SPECTATING_END',meta[:guest])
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
    return unless defined?(BS2CoopInputView)
    receipt=BS2CoopInputView.receipt
    @native_input_request=nil if receipt=='rejected'
    state=BS2CoopInputView.read_state
    if !state || state[:phase]!='waiting' || state[:paused] ||
      (@t4_marker && state[:roster_seq]!=@t4_marker[:seq]) ||
      (!@t4_marker && state && state[:roster_seq])
      close_native_command if @native_command
      return
    end
    actor=$game_actors[state[:actor]]
    unless !@spectator_notice && actor && actor.alive? && actor.hp>0 && $game_party.battle_members.include?(actor)
      close_native_command if @native_command
      return
    end
    setup_native_command(actor,state) if @native_input_request!=state[:id]
  end
  def on_native_guard
    return unless @native_input_state && @native_input_actor
    choice=['skill',@native_input_actor.guard_skill_id,-1]
    if @native_input_state[:choices].include?(choice) && BS2CoopInputView.send_choice(@native_input_state,choice)
      BS2CoopNativePreview.log('NATIVE_GUARD_SENT',@native_input_actor.id,choice[1])
      @native_deferred=[:close,@native_input_request]
    else
      @native_command.activate
    end
  rescue StandardError => e
    BS2CoopNativePreview.log('NATIVE_GUARD_ERROR',e.class,e.message)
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
    BS2CoopNativePreview.log('NATIVE_ITEM_WINDOW',ids.map{|id|[id,counts[id]].join(':')}.join(','))
  rescue StandardError=>e
    BS2CoopNativePreview.log('NATIVE_ITEM_ERROR',e.class,e.message)
    close_native_item
    @native_command.activate if @native_command
  end
  def on_native_item_ok
    item=@native_item_window.item
    return @native_item_window.activate unless item
    choices=@native_input_state[:choices].select{|v|v[0]=='item' && v[1]==item.id}
    return @native_item_window.activate if choices.empty?
    if choices.include?(['item',item.id,-1])
      if BS2CoopInputView.send_choice(@native_input_state,['item',item.id,-1])
        BS2CoopNativePreview.log('NATIVE_ITEM_SENT',@native_input_actor.id,item.id,-1)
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
    BS2CoopNativePreview.log('NATIVE_ITEM_ERROR',e.class,e.message)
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
    BS2CoopNativePreview.log('NATIVE_SKILL_WINDOW',stype,ids.join(','))
  rescue StandardError=>e
    BS2CoopNativePreview.log('NATIVE_SKILL_ERROR',e.class,e.message)
    close_native_skill
    @native_command.activate if @native_command
  end
  def on_native_skill_ok
    item=@native_skill_window.item
    return @native_skill_window.activate unless item
    choices=@native_input_state[:choices].select{|v|v[0]=='skill' && v[1]==item.id}
    return @native_skill_window.activate if choices.empty?
    if choices.include?(['skill',item.id,-1])
      if BS2CoopInputView.send_choice(@native_input_state,['skill',item.id,-1])
        BS2CoopNativePreview.log('NATIVE_SKILL_SENT',@native_input_actor.id,item.id,-1)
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
    BS2CoopNativePreview.log('NATIVE_SKILL_ERROR',e.class,e.message)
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
    BS2CoopNativePreview.log('NATIVE_ATTACK_TARGET')
  rescue StandardError => e
    BS2CoopNativePreview.log('NATIVE_TARGET_ERROR',e.class,e.message)
    @native_command.activate if @native_command
  end
  def open_native_actor
    @native_info_viewport=Viewport.new(0,@status_window.y,Graphics.width,@status_window.height)
    @native_actor_window=Window_BattleActor.new(@native_info_viewport)
    @native_actor_window.set_handler(:ok,method(:on_native_actor_ok))
    @native_actor_window.set_handler(:cancel,method(:on_native_actor_cancel))
    @native_command.deactivate
    @native_actor_window.show.activate
    BS2CoopNativePreview.log('NATIVE_ALLY_TARGET',@native_selected_skill)
  rescue StandardError=>e
    BS2CoopNativePreview.log('NATIVE_TARGET_ERROR',e.class,e.message)
    @native_skill_window.show.activate if @native_skill_window
  end
  def on_native_actor_ok
    index=@native_actor_window.index
    choice=[@native_selected_kind||'skill',@native_selected_skill,index]
    if @native_input_state[:choices].include?(choice) && BS2CoopInputView.send_choice(@native_input_state,choice)
      BS2CoopNativePreview.log(@native_selected_kind=='item' ? 'NATIVE_ITEM_SENT' : 'NATIVE_ALLY_SKILL_SENT',@native_input_actor.id,@native_selected_skill,index)
      @native_deferred=[:close,@native_input_request]
    else
      @native_actor_window.activate
    end
  rescue StandardError=>e
    BS2CoopNativePreview.log('NATIVE_CHOICE_ERROR',e.class,e.message)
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
    if @native_input_state[:choices].include?(choice) && BS2CoopInputView.send_choice(@native_input_state,choice)
      marker=@native_selected_kind=='item' ? 'NATIVE_ITEM_SENT' : (skill==@native_input_actor.attack_skill_id ? 'NATIVE_CHOICE_SENT' : 'NATIVE_SKILL_SENT')
      BS2CoopNativePreview.log(marker,@native_input_actor.id,skill,enemy.index)
      @native_deferred=[:close,@native_input_request]
    else
      @native_enemy_window.activate
    end
  rescue StandardError => e
    BS2CoopNativePreview.log('NATIVE_CHOICE_ERROR',e.class,e.message)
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
    if @native_input_state && @native_input_state[:choices].include?(choice) && BS2CoopInputView.send_choice(@native_input_state,choice)
      BS2CoopNativePreview.log('NATIVE_ESCAPE_SENT',@native_input_actor.id)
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
    BS2CoopNativePreview.log('LOCAL_BATTLE_AUDIO',cue[1],cue[2])
  rescue StandardError=>e
    BS2CoopNativePreview.log('LOCAL_BATTLE_AUDIO_ERROR',e.class,e.message)
  end
  def restore_map_audio
    return unless @played_battle_audio
    @saved_map_bgm.replay if @saved_map_bgm
    @saved_map_bgs.replay if @saved_map_bgs
    @played_battle_audio=false
    BS2CoopNativePreview.log('LOCAL_MAP_AUDIO_RESTORED')
  rescue StandardError=>e
    BS2CoopNativePreview.log('LOCAL_AUDIO_RESTORE_ERROR',e.class,e.message)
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
    # Process death and retire stale transform menus before callbacks.
    if @swapped
      before=BS2CoopNativePreview.snapshot
      update_spectator_notice(before)
      if @t4_marker && (!before || !before[:transform] || before[:transform][:seq]!=@t4_marker[:seq])
        @native_deferred=nil
        close_native_command if @native_command || @native_input_request
      end
    end
    super
    # Window_Selectable may still update its help after invoking a handler.
    # Never dispose a window during its own callback.
    apply_native_deferred
    snap=BS2CoopNativePreview.snapshot
    # A new same-troop fight is not the previous mirror's identity epoch.
    if snap && @t4_marker && snap[:transform] &&
        @t4_marker[:battle_seq]!=snap[:transform][:battle_seq]
      SceneManager.return
      return
    end
    unless snap && @swapped && snap[:troop]==@snapshot[:troop]
      @missing_since ||= Time.now
      if !@swapped || BS2CoopNativePreview.explicit_battle_end? || Time.now-@missing_since>3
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
      BS2CoopNativePreview.log('NATIVE_STATS',@seq)
    end
    @spriteset.update if @spriteset
    update_native_command
  rescue StandardError => e
    BS2CoopNativePreview.log('NATIVE_UPDATE_ERROR',e.class,e.message)
    SceneManager.return
  end
  def restore_world
    return unless @swapped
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
    BS2CoopNativePreview.active=false
  rescue StandardError => e
    BS2CoopNativePreview.log('RESTORE_ERROR',e.class,e.message)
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
    BS2CoopNativePreview.log('DISPOSE_ERROR',e.class,e.message)
  end
  def terminate
    begin
      cleanup_visual
      super
    ensure
      restore_world
      BS2CoopNativePreview.active=false
      BS2CoopNativePreview.log('NATIVE_VIEW_CLOSED')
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
      return unless SceneManager.scene_is?(Scene_CoopGuestPreview)
      begin
        Graphics.update
        Graphics.freeze
        @spriteset.dispose_characters if @spriteset
        Sound.play_battle_start
      rescue StandardError=>e
        BS2CoopNativePreview.log('NATIVE_ENTRY_PREP_ERROR',e.class,e.message)
      end
    end
    alias_method :bs2_native_preview_orig_map_terminate,:terminate
    def terminate
      entering=SceneManager.scene_is?(Scene_CoopGuestPreview)
      bs2_native_preview_orig_map_terminate
      return unless entering
      begin
        perform_battle_transition
        BS2CoopNativePreview.log('NATIVE_ENTRY_TRANSITION')
      rescue StandardError=>e
        BS2CoopNativePreview.log('NATIVE_ENTRY_TRANSITION_ERROR',e.class,e.message)
        Graphics.freeze
      end
    end
    alias_method :bs2_native_preview_orig_update,:update
    def update(*args,&block)
      result=bs2_native_preview_orig_update(*args,&block)
      if Input.trigger?(:F7)
        BS2CoopNativePreview.enter
      else
        @bs2_auto_battle_ticks=(@bs2_auto_battle_ticks||0)+1
        BS2CoopNativePreview.enter(true) if @bs2_auto_battle_ticks%6==1
      end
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
          return false if BS2CoopNativePreview.active?
          send(original,*args,&block)
        end
      end
    end
  end
end
BS2CoopNativePreview.log('HOOK installed')


