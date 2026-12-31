# encoding: UTF-8
# One explicitly limited experimental remote attack on a separate runtime guest actor.
# No extra party member, shared saves, custom damage, or production co-op rules.
module BS2CoopHostAttack
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  @queue=[]
  @pending=nil
  @counter=0
  @active=false
  @disabled=false
  @started=false
  @current_request=nil
  @seq=0
  @candidate=nil
  @opened=false
  @opened_at=nil
  @last_request=0
  def self.log(*values)
    File.open(File.join(ROOT,'host-attack.log'),'ab') {|f| f.puts(values.join(' '))}
  rescue StandardError
    nil
  end
  def self.read_fresh(filename,magic)
    p=File.join(IPC,filename)
    return nil if Time.now-File.mtime(p)>2
    raw=File.open(p,'rb'){|f| f.read(4097)}
    return nil if !raw || raw.bytesize>4096 || raw[-1,1]!="\n"
    lines=raw.split("\n")
    h=lines.shift.to_s.split("\t")
    return nil unless h[0]==magic && h[1]=='online' && h[2]=='1'
    [h,lines]
  rescue IOError,SystemCallError
    nil
  end
  def self.host_online?
    data=read_fresh('peers.tsv','BS2COOP1')
    if data && data[1].any?{|line|line.split("\t")[0]=='2'}
      @peer_seen_at=Time.now
      return true
    end
    # Atomic file replacement or a brief focus-switch must not cancel an action.
    # A real disconnect still expires after a short grace interval.
    !!(@peer_seen_at && Time.now-@peer_seen_at<=4)
  end
  def self.current_observation
    d=read_fresh('battle-observation.tsv','BS2OBS1')
    return nil unless d && d[0].length==8 && d[0][3]=~/\A[0-9]{1,16}\z/
    [d[0][3].to_i,d[0][4]]
  end
  def self.enqueue(tag,fields)
    return if @disabled
    if @queue.length>=32
      @disabled=true
      @queue.clear
      log('DISABLED queue limit')
      return
    end
    @queue << [tag,fields]
  end
  def self.enqueue_world(key,value,revision)
    return false if @disabled || @active || @queue.length>=32
    enqueue(:world,['progress_set',key,value ? 'true' : 'false',revision])
    true
  end
  def self.observe(tag,fields)
    return unless @active && !@disabled
    @seq+=1
    enqueue(tag,['battle_observe',@seq]+fields)
  end
  def self.stat_row(battler,side)
    ident=(side=='actor' ? battler.id : battler.enemy_id).to_i
    idx=battler.index.to_i
    mhp=[battler.mhp.to_i,1].max
    mmp=[battler.mmp.to_i,0].max
    hp=[[battler.hp.to_i,0].max,mhp].min
    mp=[[battler.mp.to_i,0].max,mmp].min
    tp=[[battler.tp.to_i,0].max,100].min
    ap=0
    if defined?(ATB::MAX_AP) && ATB::MAX_AP.to_f>0 && battler.respond_to?(:ap)
      ap=[[((battler.ap.to_f/ATB::MAX_AP.to_f)*1000).round,0].max,1000].min
    end
    [ident,idx,hp,mhp,mp,mmp,tp,ap].join(',')
  end
  # Capture the actual local icon/count display. Do not copy native battle
  # state or execute its turn effects in a passive peer preview.
  def self.native_status_icons(actors,enemies)
    rows=[];total=0
    [['A',actors],['E',enemies]].each do |side,members|
      members.each do |b|
        pairs=[]
        [['S',b.state_icons,b.state_turns],['B',b.buff_icons,b.buff_turns]].each do |kind,icons,turns|
          return nil unless icons.length==turns.length
          n=[24-pairs.length,icons.length].min
          icons.first(n).zip(turns.first(n)).each do |i,t|
            return nil unless i.is_a?(Integer) && (1..9999).include?(i) && t.is_a?(Integer) && (-1..9999).include?(t)
            pairs << kind+i.to_s+':'+t.to_s
          end
        end
        total+=pairs.length
        id=side=='A' ? b.id : b.enemy_id
        rows << ([side,id,b.index]+pairs).join(',')
      end
    end
    return nil if total>96 || rows.empty?
    encoded=rows.join('|')
    encoded.bytesize<=1400 ? encoded : nil
  rescue StandardError
    nil # An unsupported display must never interrupt combat observations.
  end
  def self.observe_stats
    return unless @active && !@disabled
    cancel_candidate('actor defeated') if @candidate && !actor_can_input?(@candidate[:actor])
    native_actors=$game_party.battle_members.first(4);native_enemies=$game_troop.members.first(8)
    actors=native_actors.map{|a|stat_row(a,'actor')}
    enemies=native_enemies.map{|e|stat_row(e,'enemy')}
    fields=['stats',actors.empty? ? '-' : actors.join('|'),enemies.empty? ? '-' : enemies.join('|')]
    icons=native_status_icons(native_actors,native_enemies);fields << icons if icons
    observe(:stats,fields)
  rescue StandardError => e
    log('STATS_ERROR',e.class,e.message)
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
  def self.reviewed_t4_event(troop,origin)
    return nil unless troop==4 && origin && $game_map && origin[0]==$game_map.map_id &&
      reviewed_t4_database? && $game_troop.members.map{|b|[b.enemy_id,b.index]}==[[5,0]]
    interpreter=$game_map.interpreter;id=interpreter && interpreter.instance_variable_get(:@event_id)
    return nil unless interpreter && interpreter.running? && [[51,16],[53,19]].include?([origin[0],id])
    return nil unless defined?(BS2CoopSolo) && BS2CoopSolo.original_event?(origin[0],id,4)
    id
  rescue StandardError=>e
    log('T4_CONTEXT_ERROR',e.class,e.message);nil
  end
  # The host reports only actual command336 of its native troop interpreter.
  # Native command execution is never replaced, replayed or forced by this hook.
  def self.capture_t4_transform(interpreter)
    return nil unless @active && !@disabled && @t4_event && $game_party.in_battle &&
      $game_troop && $game_troop.troop.id==4 &&
      $game_troop.instance_variable_get(:@interpreter).equal?(interpreter)
    # Only the actual verified turn-ending page may report this transform.
    # A different interpreter/list with identical parameters is not proof.
    return nil unless reviewed_t4_database?
    list=interpreter.instance_variable_get(:@list);index=interpreter.instance_variable_get(:@index)
    native_list=$data_troops[4].pages[0].list
    return nil unless list.equal?(native_list) && [1,4].include?(index) && list[index].code==336
    params=interpreter.instance_variable_get(:@params)
    return nil unless params==list[index].parameters && [[0,5],[0,7]].include?(params) && $game_troop.members.length==1
    enemy=$game_troop.members[0]
    return nil unless enemy && enemy.index==0 && [5,7].include?(enemy.enemy_id) &&
      enemy.enemy_id==@t4_enemy_id && enemy.enemy_id!=params[1] &&
      params[1]==(enemy.state?(44) ? 7 : 5)
    [enemy,enemy.enemy_id,params[1]]
  rescue StandardError=>e
    log('T4_CAPTURE_ERROR',e.class,e.message);nil
  end
  def self.observe_t4_transform(proof)
    return unless proof && @active && !@disabled && @t4_event
    enemy,before,target=proof
    return unless $game_troop.members.length==1 && $game_troop.members[0].equal?(enemy) &&
      enemy.index==0 && enemy.enemy_id==target && before==@t4_enemy_id && target!=before
    @t4_enemy_id=target
    @t4_transform_count=(@t4_transform_count||0)+1
    observe(:transform,['transform',0,before,target])
    # The next native tick's target signature changes even if the enemy
    # cycles back before rendering. Let tick perform its normal cancel +
    # capture flow; directly clearing the candidate could strand the menu.
    # Server sequence fence rejects old choices in the meantime.
    observe_stats
    log('T4_NATIVE_TRANSFORM',before,target,@t4_transform_count)
  rescue StandardError=>e
    log('T4_TRANSFORM_ERROR',e.class,e.message)
  end
  def self.begin_battle
    return if @disabled || @active || !host_online?
    obs=current_observation
    return unless obs && obs[1]!='active'
    troop=$game_troop.troop.id rescue 0
    return unless troop.is_a?(Integer) && troop>0
    @seq=obs[0]
    @active=true
    @started=false
    @candidate=nil
    @opened=false
    @current_request=nil
    @opened_at=nil
    origin=defined?(BS2CoopGuestSlot) ? BS2CoopGuestSlot.origin : nil
    @t4_event=reviewed_t4_event(troop,origin)
    @t4_enemy_id=@t4_event ? 5 : nil;@t4_transform_count=0
    if origin
      fields=['start',troop]+origin+[BS2CoopGuestSlot.participant_id,BS2CoopGuestSlot.host_left? ? 1 : 0]
      fields << @t4_event if @t4_event
      observe(:start,fields)
    else
      observe(:start,['start',troop])
    end
    @audio_last=nil;@battle_bgm=nil
    observe_audio(true)
    observe_stats
    log('BATTLE_OBS_START',troop)
  rescue StandardError => e
    log('START_ERROR',e.class,e.message)
    @active=false
  end
  def self.observe_audio(force=false)
    return unless @active && defined?(RPG::BGM)
    return if !force && defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.host_left?
    bgm=RPG::BGM.last
    return unless bgm
    name=bgm.name.to_s.encode('UTF-8')
    return if name.bytesize>40 || name.include?('/') || name.include?("\\") || name.include?(':') || name.include?('..') || name.include?('"') || name=~/[[:cntrl:]]/
    cue=[name,bgm.volume.to_i,bgm.pitch.to_i]
    return if cue==@audio_last
    @audio_last=cue;@battle_bgm=bgm.dup
    observe(:audio,['audio',name.unpack('H*')[0],cue[1],cue[2]])
    log('BATTLE_AUDIO_CUE',cue[1],cue[2])
  rescue StandardError=>e
    log('BATTLE_AUDIO_ERROR',e.class,e.message)
  end
  def self.resume_battle_audio
    @battle_bgm.replay if @active && @battle_bgm
  rescue StandardError=>e
    log('BATTLE_AUDIO_RESUME_ERROR',e.class,e.message)
  end
  def self.host_joined
    observe(:host_join,['host_join'])
    observe_stats
  end
  def self.host_left
    observe(:host_leave,['host_leave'])
    observe_stats
  end
  def self.participant_joined(id)
    observe(:join,['join',id])
    observe_stats
  end
  def self.action(subject,action)
    return unless @active && subject && action && action.item
    side=subject.actor? ? 'actor' : 'enemy'
    id=side=='actor' ? (subject.respond_to?(:id) ? subject.id : 0) : (subject.enemy_id rescue 0)
    observe(:action,['action',side,id,action.item.id])
    observe_stats
    log('ENGINE_ACTION',side,id,action.item.id)
  rescue StandardError => e
    log('ACTION_ERROR',e.class,e.message)
  end
  def self.end_battle(result)
    return unless @active
    observe(:end,['end',result]) if [0,1,2].include?(result)
    @active=false
    @candidate=nil
    @opened=false
    @current_request=nil
    log('BATTLE_OBS_END',result)
  rescue StandardError
    @active=false
  end
  def self.targets_for_scope(scope,enemies,alive,dead)
    return enemies if scope==1
    return alive if scope==7
    return dead if scope==9
    return [-1] if [2,3,4,5,6,11].include?(scope)
    return [-1] if (scope==8 && !alive.empty?) || (scope==10 && !dead.empty?)
    []
  end
  def self.host_spectating?
    return false unless defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.battle_active? && BS2CoopGuestSlot.participating? && !BS2CoopGuestSlot.host_left?
    actors=$game_party.battle_members.reject{|a|a.id==BS2CoopGuestSlot.guest_id}
    guest=$game_actors[BS2CoopGuestSlot.guest_id]
    guest && guest.alive? && guest.hp>0 && !actors.empty? && actors.none?{|a|a.alive? && a.hp>0}
  end
  def self.actor_can_input?(actor)
    actor && actor.alive? && actor.hp>0
  end
  def self.target_signature
    [$game_party.battle_members.map{|a|[a.id,a.index,a.alive?]},
     $game_troop.members.map{|e|[e.index,e.enemy_id,e.alive?]},@t4_transform_count]
  end
  def self.capture(scene)
    return unless @active && !@disabled && @candidate.nil?
    actor=BattleManager.actor
    return unless actor_can_input?(actor) && actor.respond_to?(:id) && actor.id>0 && actor.input
    return unless defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id==actor.id
    skill=actor.attack_skill_id
    item=$data_skills[skill]
    return unless item && actor.usable?(item)
    targets=$game_troop.alive_members.map{|enemy| enemy.index}.select{|i| i.is_a?(Integer) && (0..63).include?(i)}.uniq.first(8)
    return if targets.empty?
    guard=actor.guard_skill_id
    guard_item=$data_skills[guard]
    guard=0 unless guard!=skill && guard_item && actor.usable?(guard_item)
    options={['skill',skill]=>targets}
    options[['escape',0]]=[-1] if BS2CoopGuestSlot.escape_available?
    options[['skill',guard]]=[-1] if guard>0
    friends=$game_party.battle_members
    alive=friends.select{|b|b.alive?}.map{|b|b.index}
    dead=friends.select{|b|b.dead?}.map{|b|b.index}
    counts={}
    actor.skills.sort_by{|v|v.id}.each do |v|
      next if options.has_key?(['skill',v.id]) || !actor.usable?(v) || options.length>=48
      available=targets_for_scope(v.scope,targets,alive,dead)
      options[['skill',v.id]]=available unless available.empty?
    end
    if defined?(BS2CoopGuestInventory) && BS2CoopGuestInventory.ready?
      BS2CoopGuestInventory.items.each do |v|
        next if options.length>=64 || !actor.usable?(v)
        qty=BS2CoopGuestInventory.item_number(v)
        available=targets_for_scope(v.scope,targets,alive,dead)
        next if qty<=0 || available.empty?
        options[['item',v.id]]=available
        counts[v.id]=qty
      end
    end
    @candidate={:scene=>scene,:actor=>actor,:id=>actor.id,:action=>actor.input,:old_item=>actor.input.item,:skill=>skill,:targets=>targets,:guard=>guard,:options=>options,:counts=>counts,:targets_signature=>target_signature}
    @current_request=nil
    @opened=false
    @opened_at=nil
    log('CANDIDATE',actor.id,skill,targets.join(','))
  rescue StandardError => e
    @candidate=nil
    log('CAPTURE_ERROR',e.class,e.message)
  end
  def self.pump
    return if (defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?) || (defined?(BS2CoopReverseHostJoin) && BS2CoopReverseHostJoin.busy?)
    return if @disabled
    if @pending
      p=File.join(IPC,'receipt.tsv')
      begin
        raw=File.open(p,'rb'){|f| f.read(513)}
        if raw && raw.bytesize<=512 && raw[-1,1]=="\n"
          a=raw.strip.split("\t")
          if a[0]==@pending[0]
            tag=@pending[1]
            rid=@pending[3]
            @pending=nil
            log('RECEIPT',tag,a[1])
            if tag==:world
              BS2CoopSharedEvent.receipt(a[1]) if defined?(BS2CoopSharedEvent)
            elsif a[1]!='changed'
              @disabled=true;@queue.clear;@candidate=nil
              return
            end
            @started=true if tag==:start
            if tag==:open
              if @candidate && @current_request==rid
                @opened=true
              else
                enqueue(:cancel,['battle_input_finish',rid,'false'])
              end
            end
            @opened_at=Time.now if tag==:open
            @opened=false if tag==:finish || tag==:cancel
          end
        end
      rescue IOError,SystemCallError
      end
      if @pending && Time.now-@pending[2]>10
        log('DISABLED command timeout')
        @disabled=true;@queue.clear;@candidate=nil;@pending=nil
      end
    end
    return if @pending || @queue.empty? || !read_fresh('peers.tsv','BS2COOP1')
    tag,fields=@queue.shift
    @counter+=1
    req='H'+Time.now.to_i.to_s+rand(1000000).to_s+@counter.to_s
    row=([req]+fields).join("\t")+"\n"
    File.open(File.join(IPC,'command.tsv'),'wb'){|f| f.write(row)}
    @pending=[req,tag,Time.now,fields[1]]
  rescue StandardError => e
    log('PUMP_ERROR',e.class,e.message)
    @disabled=true;@queue.clear;@candidate=nil
  end
  def self.selection
    d=read_fresh('battle-input.tsv','BS2INPUT1')
    return nil unless d
    h,rows=d
    return nil unless h.length==7 && h[3]==@current_request.to_s && h[4].to_i==@candidate[:id] && h[5]=='selected' && h[6]=='0'
    row=rows.find{|line|line.start_with?("S\t")}
    return nil unless row
    a=row.split("\t")
    return nil unless a.length==4 && ['skill','item','escape'].include?(a[1]) && a[2]=~/\A[0-9]{1,6}\z/ && a[3]=~/\A-?[0-9]{1,2}\z/
    [a[1],a[2].to_i,a[3].to_i]
  end
  def self.valid_candidate?(scene)
    a=@candidate
    a && actor_can_input?(a[:actor]) && a[:scene].equal?(scene) && BattleManager.actor.equal?(a[:actor]) && a[:actor].input.equal?(a[:action]) && a[:action].item.equal?(a[:old_item])
  rescue StandardError
    false
  end
  def self.waiting_for_guest?
    return false unless @active && @candidate && !@disabled
    a=@candidate
    BattleManager.actor.equal?(a[:actor]) && a[:actor].input.equal?(a[:action])
  rescue StandardError
    false
  end
  def self.cancel_candidate(reason)
    log('CANDIDATE_CANCEL',reason)
    enqueue(:cancel,['battle_input_finish',@current_request,'false']) if @opened && @current_request && !@disabled
    @candidate=nil
    @opened=false
    @current_request=nil
    @current_request=nil
  end
  # Native ATB waits on the active actor's command window. Canceling the
  # remote request alone leaves it waiting forever if that actor dies.
  def self.release_dead_actor_input(scene)
    return false unless @active && defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.participating?
    actor=BattleManager.actor
    return false unless actor && actor.dead? && $game_party.battle_members.any?{|a|a.alive?}
    windows=[:@actor_command_window,:@party_command_window,:@skill_window,:@item_window,:@actor_window,:@enemy_window].map{|iv|scene.instance_variable_get(iv)}.compact
    return false unless windows.any?{|w|w.active}
    cancel_candidate('actor defeated') if @candidate
    actor.clear_actions
    windows.each{|w|w.deactivate;w.close}
    BattleManager.clear_actor
    scene.send(:refresh_status)
    log('DEAD_INPUT_RELEASE',actor.id)
    scene.send(:start_party_command_selection)
    true
  end
  def self.tick(scene)
    pump
    return if release_dead_actor_input(scene)
    return unless @active && @started && @candidate && !@disabled
    return cancel_candidate('host manual fallback') if Input.trigger?(:F7) && !host_spectating?
    return cancel_candidate('actor changed') unless valid_candidate?(scene)
    if @candidate[:targets_signature]!=target_signature
      cancel_candidate('target roster changed')
      capture(scene)
      return
    end
    return cancel_candidate('guest offline') unless host_online?
    unless @current_request
      return if @pending || !@queue.empty?
      a=@candidate
      option=a[:options].map do |key,targets|
        kind,sid=key
        text=kind+':'+sid.to_s+':'+targets.join(',')
        text+=':'+a[:counts][sid].to_s if kind=='item'
        text
      end.join(';')
      @last_request+=1
      @current_request=@last_request
      enqueue(:open,['battle_input_open',@current_request,a[:id],option])
      log('OFFERED',a[:id],option)
      return
    end
    return unless @opened
    return cancel_candidate('timeout') if @opened_at && Time.now-@opened_at>60
    ch=selection
    return unless ch
    a=@candidate
    kind,sid,target=ch
    if kind=='escape'
      return cancel_candidate('escape not offered') unless sid==0 && target==-1 && a[:options][['escape',0]]==[-1]
      outcome=BS2CoopGuestSlot.try_escape(a[:actor])
      return cancel_candidate('escape unavailable') if outcome==:unavailable
      rid=@current_request;@current_request=nil;@opened=false;@candidate=nil
      enqueue(:finish,['battle_input_finish',rid,'true'])
      observe(outcome==:left ? :leave : :escape_failed,[outcome==:left ? 'leave' : 'escape_failed',a[:id]])
      observe_stats
      if outcome==:left && BS2CoopGuestSlot.host_left?
        BattleManager.process_abort
      else
        scene.send(:turn_start)
      end
      return
    end
    guarding=kind=='skill' && a[:guard]>0 && sid==a[:guard] && target==-1
    attacking=kind=='skill' && sid==a[:skill] && a[:targets].include?(target)
    offered=a[:options][[kind,sid]]
    return cancel_candidate('invalid selection') unless offered && offered.include?(target)
    actor=a[:actor];action=a[:action]
    selected=kind=='item' ? $data_items[sid] : $data_skills[sid]
    return cancel_candidate('action no longer usable') unless selected && actor.usable?(selected)
    if kind=='item'
      return cancel_candidate('guest item no longer owned') unless defined?(BS2CoopGuestInventory) && BS2CoopGuestInventory.item_number(selected)>0
    elsif !guarding && !attacking
      return cancel_candidate('skill not learned') unless actor.skills.any?{|v|v.id==selected.id}
    end
    if !guarding && !attacking
      return cancel_candidate('scope changed') unless ([1,7,9].include?(selected.scope) && target>=0) || ([2,3,4,5,6,8,10,11].include?(selected.scope) && target==-1)
    end
    if target>=0
      if attacking || selected.scope==1
        return cancel_candidate('enemy target no longer alive') unless $game_troop.alive_members.any?{|enemy|enemy.index==target}
      elsif selected.scope==7
        return cancel_candidate('ally target no longer alive') unless $game_party.battle_members.any?{|b|b.index==target && b.alive?}
      elsif selected.scope==9
        return cancel_candidate('ally target no longer dead') unless $game_party.battle_members.any?{|b|b.index==target && b.dead?}
      end
    end
    rid=@current_request
    @current_request=nil
    @opened=false
    if guarding
      action.set_guard
      action.target_index=-1
    elsif attacking
      action.set_attack
      action.target_index=target
    elsif kind=='item'
      action.set_item(sid)
      action.target_index=target
    else
      action.set_skill(sid)
      action.target_index=target
      actor.last_skill.object=selected if actor.respond_to?(:last_skill) && actor.last_skill
    end
    win=scene.instance_variable_get(:@actor_command_window)
    win.deactivate if win && win.respond_to?(:deactivate)
    @candidate=nil
    enqueue(:finish,['battle_input_finish',rid,'true'])
    marker=kind=='item' ? 'REMOTE_ITEM_SELECTED' : (guarding ? 'REMOTE_GUARD_SELECTED' : (attacking ? 'REMOTE_ATTACK_SELECTED' : 'REMOTE_SKILL_SELECTED'))
    log(marker,a[:id],sid,target)
    scene.send(:next_command)
  rescue StandardError => e
    log('HOST_ATTACK_ERROR',e.class,e.message)
    @disabled=true;@queue.clear;@candidate=nil
  end
end

if defined?(Game_Interpreter) && (Game_Interpreter.method_defined?(:command_336) ||
    Game_Interpreter.private_method_defined?(:command_336))
  class Game_Interpreter
    bs2_t4_private=private_method_defined?(:command_336)
    alias_method :bs2_t4_orig_command_336,:command_336
    def command_336(*args,&block)
      proof=BS2CoopHostAttack.capture_t4_transform(self)
      result=bs2_t4_orig_command_336(*args,&block)
      BS2CoopHostAttack.observe_t4_transform(proof)
      result
    end
    private :command_336 if bs2_t4_private
  end
end

if defined?(BattleManager)
  singleton=class << BattleManager;self;end
  if BattleManager.respond_to?(:battle_start)
    singleton.class_eval do
      alias_method :bs2_host_attack_orig_start,:battle_start
      def battle_start(*args,&block)
        result=bs2_host_attack_orig_start(*args,&block)
        BS2CoopHostAttack.begin_battle
        result
      end
    end
  end
  if BattleManager.respond_to?(:battle_end)
    singleton.class_eval do
      alias_method :bs2_host_attack_orig_end,:battle_end
      def battle_end(*args,&block)
        BS2CoopHostAttack.end_battle(args[0])
        bs2_host_attack_orig_end(*args,&block)
      end
    end
  end
end
if defined?(Scene_Base) && Scene_Base.method_defined?(:update_basic)
  class Scene_Base
    alias_method :bs2_host_attack_orig_basic,:update_basic
    def update_basic(*args,&block)
      result=bs2_host_attack_orig_basic(*args,&block)
      BS2CoopHostAttack.pump
      result
    end
  end
end
if defined?(Scene_Battle) && Scene_Battle.method_defined?(:start_actor_command_selection) && Scene_Battle.method_defined?(:update) && Scene_Battle.method_defined?(:execute_action)
  class Scene_Battle
    alias_method :bs2_host_attack_orig_actor_selection,:start_actor_command_selection
    alias_method :bs2_host_attack_orig_update,:update
    alias_method :bs2_host_attack_orig_execute,:execute_action
    def start_actor_command_selection(*args,&block)
      result=bs2_host_attack_orig_actor_selection(*args,&block)
      BS2CoopHostAttack.capture(self)
      result
    end
    def update(*args,&block)
      result=bs2_host_attack_orig_update(*args,&block)
      BS2CoopHostAttack.tick(self)
      bs2_update_spectator_notice
      result
    end
    def bs2_update_spectator_notice
      if BS2CoopHostAttack.host_spectating?
        return if @bs2_spectator_notice
        @bs2_spectator_notice=Sprite.new
        b=Bitmap.new([Graphics.width-16,280].min,28)
        @bs2_spectator_notice.bitmap=b;@bs2_spectator_notice.x=8;@bs2_spectator_notice.y=8;@bs2_spectator_notice.z=500
        b.fill_rect(0,0,b.width,b.height,Color.new(0,0,0,185));b.font.size=16
        b.draw_text(0,0,b.width,b.height,'Spectating - wait for revival',1)
        BS2CoopHostAttack.log('HOST_SPECTATING')
      elsif @bs2_spectator_notice
        bs2_dispose_spectator_notice
        BS2CoopHostAttack.log('HOST_SPECTATING_END')
      end
    rescue StandardError=>e
      BS2CoopHostAttack.log('SPECTATOR_NOTICE_ERROR',e.class,e.message)
    end
    def bs2_dispose_spectator_notice
      if @bs2_spectator_notice && !@bs2_spectator_notice.disposed?
        @bs2_spectator_notice.bitmap.dispose if @bs2_spectator_notice.bitmap && !@bs2_spectator_notice.bitmap.disposed?
        @bs2_spectator_notice.dispose
      end
      @bs2_spectator_notice=nil
    end
    if method_defined?(:terminate)
      alias_method :bs2_spectator_orig_terminate,:terminate
      def terminate(*args,&block)
        bs2_dispose_spectator_notice
        bs2_spectator_orig_terminate(*args,&block)
      end
    end
    def execute_action(*args,&block)
      subject=@subject
      action=subject.current_action if subject && subject.respond_to?(:current_action)
      # Record only a genuinely executed engine action, with no synthetic damage.
      result=bs2_host_attack_orig_execute(*args,&block)
      BS2CoopHostAttack.action(subject,action)
      result
    end
  end
  BS2CoopHostAttack.log('HOOK installed')
else
  BS2CoopHostAttack.log('HOOK skipped')
end



# Leave the command window active so ATB wait behaviour is preserved,
# but temporarily ignore host keyboard commands for a guest-owned actor.
# F7 on the host releases the local fallback in case the guest disconnects.
if defined?(Window_ActorCommand)
  [:process_handling,:process_cursor_move,:process_ok,:process_cancel].each do |method|
    original=("bs2_guest_input_lock_orig_"+method.to_s).to_sym
    if Window_ActorCommand.method_defined?(method) && !Window_ActorCommand.method_defined?(original)
      Window_ActorCommand.class_eval do
        alias_method original,method
        define_method(method) do |*args,&block|
          # The reverse mirror owns no native BattleManager. Its command
          # callbacks are controlled by the separate reverse input lane.
          if defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?
            return send(original,*args,&block)
          end
          actor=BattleManager.actor
          return if BS2CoopHostAttack.waiting_for_guest? || (actor && !BS2CoopHostAttack.actor_can_input?(actor))
          # A dead host cannot commandeer the living guest while connected.
          return if actor && actor.id==BS2CoopGuestSlot.guest_id && BS2CoopHostAttack.host_spectating? && BS2CoopHostAttack.host_online?
          send(original,*args,&block)
        end
      end
    end
  end
  BS2CoopHostAttack.log('GUEST_INPUT_LOCK installed')
end


# Host fell in a shared battle that the guest won. The original engine
# revives to 1 HP on native battle end; defer the normal local death event
# until the original victory branch has completed on the map.
module BS2CoopHostDeath
  @pending=nil
  def self.busy?;!!@pending;end
  def self.running?;@pending && @pending[:running];end
  def self.log(*v);BS2CoopHostAttack.log(*v);end
  # A reviewed native map encounter already has common event 11 in its
  # defeat branch. Isolate the clone, never execute a second host death.
  def self.native_defeat_eligible?
    return false if @pending || !BS2CoopGuestSlot.battle_active? || !BS2CoopGuestSlot.participating? || BS2CoopGuestSlot.host_left?
    guest_id=BS2CoopGuestSlot.guest_id;guest=$game_actors[guest_id]
    locals=$game_party.battle_members.reject{|a|a.id==guest_id}
    return false unless guest && guest.dead? && !locals.empty? && locals.all?{|a|a.dead?}
    i=$game_map.interpreter;event=i && i.instance_variable_get(:@event_id)
    return false unless i && i.running? && event.is_a?(Integer) && event>0 && $game_troop.troop
    BS2CoopSolo.original_event?($game_map.map_id,event,$game_troop.troop.id)
  rescue StandardError=>e;log('HOST_NATIVE_DEFEAT_ELIGIBILITY_ERROR',e.class,e.message);false;end
  def self.capture_native_defeat
    return false unless native_defeat_eligible?
    guest_id=BS2CoopGuestSlot.guest_id
    locals=$game_party.battle_members.reject{|a|a.id==guest_id}
    @pending={:guest=>guest_id,:host=>locals.first.id,:running=>false,:native_both=>true}
    log('HOST_NATIVE_GROUP_DEFEAT_CAPTURED',locals.first.id,guest_id)
    true
  end
  def self.isolate_after_native_end(result)
    p=@pending
    return unless p && p[:native_both] && !p[:running] && result==2
    actor=$game_party.leader
    raise 'native group defeat host identity unavailable' unless actor && actor.id==p[:host]
    p[:host_char]=BS2CoopGuestCharacter.capture(actor,actor.id);p[:gold]=$game_party.gold
    p[:guest_char]=BS2CoopGuestCharacter.export;p[:guest_bag]=BS2CoopGuestInventory.export
    raise 'native group defeat guest state unavailable' unless p[:guest_char] && p[:guest_bag] && [0,1].include?(p[:guest_char][:hp])
    p[:map]=$game_map.map_id;p[:running]=true
    $game_party.remove_actor(p[:guest])
    log('HOST_NATIVE_GROUP_DEFEAT_GUEST_ISOLATED',p[:guest],p[:guest_char][:hp],p[:guest_bag][:gold])
  rescue StandardError=>e
    recover(e)
  end
  def self.capture_before_end(result)
    return unless result==0 && !@pending && BS2CoopGuestSlot.battle_active? && BS2CoopGuestSlot.participating? && !BS2CoopGuestSlot.host_left?
    guest_id=BS2CoopGuestSlot.guest_id;guest=$game_actors[guest_id]
    locals=$game_party.battle_members.reject{|a|a.id==guest_id}
    return unless guest && guest.alive? && !locals.empty? && locals.all?{|a|a.dead?}
    @pending={:guest=>guest_id,:host=>locals.first.id,:running=>false}
    log('HOST_DEATH_DEFERRED',locals.first.id,guest_id)
  end
  def self.try_start
    p=@pending
    return unless p && !p[:native_both] && !p[:running] && !$game_party.in_battle && BS2Progress.safe_map?
    common=$data_common_events[11]
    actor=$game_party.leader
    raise 'native death unavailable' unless common && common.list && actor && actor.id==p[:host]
    p[:before]=Marshal.dump(DataManager.make_save_contents)
    p[:host_char]=BS2CoopGuestCharacter.capture(actor,actor.id)
    p[:gold]=$game_party.gold
    p[:guest_char]=BS2CoopGuestCharacter.export
    p[:guest_bag]=BS2CoopGuestInventory.export
    raise 'guest state unavailable' unless p[:guest_char] && p[:guest_bag]
    p[:flags]=BS2Progress::RULES.values.map{|parts|[parts,BS2Progress.local_value(parts)]}
    p[:map]=$game_map.map_id
    p[:running]=true
    # The guest is not part of this local death event; retain its actual
    # synthetic actor in memory and restore party membership afterward.
    $game_party.remove_actor(p[:guest])
    $game_map.interpreter.setup(common.list,0)
    log('HOST_NATIVE_DEATH_SEQUENCE_START',p[:map],p[:gold])
  rescue StandardError=>e
    recover(e)
  end
  def self.try_finish
    p=@pending
    return unless p && p[:running] && BS2Progress.safe_map?
    actor=$game_party.leader
    actual=actor && BS2CoopGuestCharacter.capture(actor,actor.id)
    old=p[:host_char]
    raise 'unsupported host death changes' unless actual && actual[:template]==old[:template] && actual[:class_id]==old[:class_id] && actual[:level]==old[:level] && actual[:exp]==old[:exp] && actual[:equips]==old[:equips] && actual[:hp]>0 && $game_party.gold<=p[:gold]
    $game_party.add_actor(p[:guest]) unless $game_party.all_members.any?{|a|a.id==p[:guest]}
    raise 'guest state changed in host death' unless BS2CoopGuestCharacter.export==p[:guest_char] && BS2CoopGuestInventory.export==p[:guest_bag]
    # The shared world already completed the fight. Local death must not
    # revert its shared victory or other reviewed shared event flags.
    if p[:native_both]
      log('HOST_NATIVE_GROUP_DEFEAT_GUEST_RESTORED',p[:guest],p[:guest_char][:hp],p[:guest_bag][:gold])
    else
      p[:flags].each{|parts,value|BS2Progress.set_local(parts,value) if BS2Progress.valid_value?(parts,value) && BS2Progress.local_value(parts)!=value}
      log('HOST_NATIVE_DEATH_SEQUENCE_DONE',p[:map],$game_map.map_id,actor.hp,$game_party.gold)
    end
    @pending=nil
  rescue StandardError=>e
    recover(e)
  end
  def self.recover(error)
    p=@pending
    return false unless p
    if p[:native_both]
      # Do not roll back an original host defeat interpreter; only restore
      # the guest state and membership from the post-battle snapshot.
      if p[:guest_bag] && p[:guest_char]
        BS2CoopGuestInventory.import_checkpoint(p[:guest_bag])
        a=$game_actors[p[:guest]]
        BS2CoopGuestInventory.with_bag{BS2CoopGuestCharacter.apply(a,p[:guest_char])} if a
        $game_party.add_actor(p[:guest]) if a && !$game_party.all_members.any?{|x|x.id==p[:guest]}
      end
    elsif p[:before]
      DataManager.extract_save_contents(Marshal.load(p[:before]))
      $game_message=Game_Message.new;$game_temp=Game_Temp.new
      BS2CoopGuestInventory.import_checkpoint(p[:guest_bag]) if p[:guest_bag]
      SceneManager.goto(Scene_Map)
    end
    log('HOST_NATIVE_DEATH_RECOVERED',error.class,error.message)
    @pending=nil
    true
  rescue StandardError=>e
    log('HOST_NATIVE_DEATH_RECOVERY_ERROR',e.class,e.message)
    false
  end
end
if defined?(BattleManager)
  class << BattleManager
    alias_method :bs2_host_death_orig_process_defeat,:process_defeat
    def process_defeat(*args,&block)
      BS2CoopHostDeath.capture_native_defeat
      bs2_host_death_orig_process_defeat(*args,&block)
    end
    alias_method :bs2_host_death_orig_end,:battle_end
    def battle_end(result,*args,&block)
      BS2CoopHostDeath.capture_before_end(result)
      r=bs2_host_death_orig_end(result,*args,&block)
      BS2CoopHostDeath.isolate_after_native_end(result)
      r
    end
  end
end
if defined?(Scene_Map)
  class Scene_Map
    alias_method :bs2_host_death_orig_update,:update
    def update(*args,&block)
      BS2CoopHostDeath.try_start unless BS2CoopHostDeath.running?
      r=bs2_host_death_orig_update(*args,&block)
      BS2CoopHostDeath.try_finish if SceneManager.scene_is?(Scene_Map)
      r
    rescue StandardError=>e
      raise unless BS2CoopHostDeath.running? && BS2CoopHostDeath.recover(e)
    end
  end
end
