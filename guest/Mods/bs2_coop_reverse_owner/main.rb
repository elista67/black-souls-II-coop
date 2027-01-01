# encoding: UTF-8
# Experimental guest-owned native battle: host joining, actions and settlement.
if ENV['BS2_REVERSE_JOIN_PRIVATE']=='1'
module BS2CoopReverseOwner
  ROOT = File.expand_path(File.dirname(__FILE__))
  IPC = File.join(File.dirname(ROOT), 'bs2_coop_probe')
  MAX_SEQ = 9007199254740991
  MAX_QUEUE = 32
  START_WAIT = 2.0
  RECEIPT_WAIT = 5.0
  END_WAIT = 3.0
  PERIOD = 0.5
  @lease_id = nil
  @counter = 0
  @nonce = (Time.now.to_f * 1000).to_i.to_s(36)
  @queue = []
  @pending = nil
  @native_active = false
  @disabled = false

  def self.log(*v)
    File.open(File.join(ROOT, 'reverse-owner.log'), 'ab') {|f| f.puts(v.join(' '))}
  rescue StandardError
    nil
  end

  def self.multi_enemy_roster(map,event,troop)
    return [8] if map==53 && event==15 && troop==8
    return nil unless map==37 && event==BS2BuildProfile.tier_event_id
    {65=>[40],66=>[40,40],67=>[40,40,40],68=>[41],69=>[41,41],70=>[41,41,41]}[troop]
  end
  # The singleton tier1 proof reuses the known native turn-0 page shape.
  # Do not let an unreviewed transform/phase or arbitrary AI enter this lane.
  def self.reviewed_tier1_single_troop?(db,troop)
    return true unless troop==65
    return false unless db && db.pages.length==1
    page=db.pages[0];c=page.condition;list=page.list
    return false unless page.span==0 && c && c.turn_valid && c.turn_a==0 && c.turn_b==0 &&
      ![c.turn_ending,c.enemy_valid,c.actor_valid,c.switch_valid].any? &&
      list.map{|cmd|cmd.code}==[111,101,401,117,337,230,331,121,0,411,0,412,0] &&
      list.map{|cmd|cmd.indent}==[0,1,1,1,1,1,1,1,1,0,1,0,0] &&
      list[0].parameters==[0,6,0] && list[1].parameters.length==4 && list[1].parameters[1,3]==[0,1,2] &&
      list[2].parameters.length==1 && list[3].parameters==[50] && list[4].parameters==[0,218] &&
      list[5].parameters==[15] && list[6].parameters==[0,1,1,13,true] && list[7].parameters==[6,6,1] &&
      list[8,5].all?{|cmd|cmd.parameters.empty?}
    enemy=$data_enemies[40]
    enemy && enemy.params==[300,400,40,50,110,50,60,8] && enemy.note.empty? &&
      enemy.actions.map{|a|[a.skill_id,a.condition_type,a.rating]}==[[49,0,5],[222,0,5]]
  rescue StandardError
    false
  end
  # The tier2 candidate only permits the original no-op page and reviewed
  # ordinary enemy action list. No phase/transform or custom event admission.
  def self.reviewed_tier2_troop?(db,troop)
    return true unless [68,69,70].include?(troop)
    return false unless db && db.pages.length==1
    page=db.pages[0];c=page.condition
    return false unless page.span==0 && page.list.length==1 && page.list[0].code==0 && page.list[0].parameters==[] &&
      c && ![c.turn_valid,c.turn_ending,c.enemy_valid,c.actor_valid,c.switch_valid].any?
    enemy=$data_enemies[41]
    enemy && enemy.note.empty? &&
      enemy.actions.map{|a|[a.skill_id,a.condition_type,a.rating]}==[[49,0,5],[222,0,5]]
  rescue StandardError
    false
  end
  # Exact T8 ordinary native branch: one standard turn-zero page and
  # alternating native AI. This checksum is only a local metadata drift guard;
  # archive/install identity remains the existing cryptographic verification.
  def self.t8_metadata_crc(value)
    return nil unless value.is_a?(String)
    crc=0xffffffff
    value.each_byte do |b|
      crc ^= b
      8.times{crc=(crc>>1)^((crc&1)==1 ? 0xedb88320 : 0)}
    end
    crc ^ 0xffffffff
  end
  def self.reviewed_t8_troop?(db,troop)
    return true unless troop==8
    return false unless db && db.pages.length==1
    page=db.pages[0];c=page.condition;list=page.list
    return false unless page.span==0 && c && c.turn_valid && c.turn_a==0 && c.turn_b==0 &&
      ![c.turn_ending,c.enemy_valid,c.actor_valid,c.switch_valid].any? &&
      list.map{|cmd|cmd.code}==[111,101,401,117,337,230,331,121,0,411,0,412,0] &&
      list.map{|cmd|cmd.indent}==[0,1,1,1,1,1,1,1,1,0,1,0,0] &&
      list[0].parameters==[0,6,0] && list[1].parameters.length==4 && list[1].parameters[1,3]==[0,1,2] &&
      list[2].parameters.length==1 && list[3].parameters==[50] && list[4].parameters==[0,218] &&
      list[5].parameters==[15] && list[6].parameters==[0,1,1,13,true] && list[7].parameters==[6,6,1] &&
      list[8,5].all?{|cmd|cmd.parameters.empty?}
    enemy=$data_enemies[8];empty=$data_skills[7];hit=$data_skills[60]
    return false unless enemy && enemy.params==[600,50,70,30,6,30,35,8] &&
      enemy.gold==250 && enemy.exp==0 && enemy.note.bytesize==12 && t8_metadata_crc(enemy.note)==1188818121 &&
      enemy.actions.map{|a|[a.skill_id,a.condition_type,a.condition_param1,a.condition_param2,a.rating]}==[[7,1,1,2,5],[60,1,2,2,5]] &&
      enemy.features.map{|a|[a.code,a.data_id,a.value]}.sort==[[11,9,1.2],[13,1,0.0],[13,7,0.0],[13,8,0.0],[13,13,2.0],[22,0,0.95],[31,1,100]].sort &&
      enemy.drop_items.map{|a|[a.kind,a.data_id,a.denominator]}==[[1,3,2],[1,9,5],[0,1,1]]
    return false unless empty && hit && [empty.scope,empty.hit_type,empty.mp_cost,empty.tp_cost,empty.repeats,empty.stype_id,empty.occasion,empty.speed,empty.success_rate]==[0,0,0,0,1,0,1,0,100] &&
      empty.tp_gain==4 && empty.note.empty? && empty.effects.empty? && empty.damage.type==0 && empty.damage.element_id==0 && empty.damage.variance==20 &&
      !empty.damage.critical && empty.damage.formula.bytesize==1 && t8_metadata_crc(empty.damage.formula)==4108050209 &&
      [hit.scope,hit.hit_type,hit.mp_cost,hit.tp_cost,hit.repeats,hit.stype_id,hit.occasion,hit.speed,hit.success_rate]==[1,1,0,0,1,0,1,0,100] &&
      hit.tp_gain==5 && hit.note.bytesize==87 && t8_metadata_crc(hit.note)==925419662 &&
      hit.damage.type==1 && hit.damage.element_id==1 && hit.damage.variance==20 && hit.damage.critical &&
      hit.damage.formula.bytesize==21 && t8_metadata_crc(hit.damage.formula)==1425121049
    hit.effects.map{|a|[a.code,a.data_id,a.value1,a.value2]}==[[21,0,1.0,0.0]]
  rescue StandardError
    false
  end
  def self.reviewed_encounter?(map,event,troop)
    (map==51 && [13,14].include?(event) && troop==1) || !!multi_enemy_roster(map,event,troop)
  end
  def self.native_multi_enemy_roster?(map,event,troop)
    expected=multi_enemy_roster(map,event,troop);return true unless expected
    db=$data_troops[troop]
    return false unless db && db.members.map{|m|[m.enemy_id,m.hidden]}==expected.map{|id|[id,false]} && reviewed_tier1_single_troop?(db,troop) && reviewed_tier2_troop?(db,troop) && reviewed_t8_troop?(db,troop)
    $game_troop && $game_troop.members.map{|b|[b.enemy_id,b.index]}==expected.each_with_index.map{|id,i|[id,i]}
  end
  def self.eligible_local
    return nil unless defined?(BS2CoopSolo) && BS2CoopSolo.instance_variable_get(:@running)
    p = BS2CoopSolo.instance_variable_get(:@local)
    return nil unless p && p[:started] && p[:lease_id].is_a?(Integer) &&
      (1..MAX_SEQ).include?(p[:lease_id]) && reviewed_encounter?(p[:map],p[:event],p[:troop])
    p
  rescue StandardError
    nil
  end

  # Status is a dedicated read-only bridge file; no legacy lane files used.
  # The fixed encounter origin is supplied by the approved server lease.
  def self.read_status
    path = File.join(IPC, 'reverse-status.tsv')
    return nil if Time.now - File.mtime(path) > 2
    raw = File.open(path, 'rb') {|f| f.read(513)}
    return nil unless raw && raw.bytesize <= 512 && raw[-1,1] == "\n"
    a = raw.strip.split("\t")
    return nil unless a.length == 20 && a[0] == 'BS2REVERSE1' &&
      a[1] == 'online' && a[2] == '2' && a[6] == '2' && a[7] == '1' &&
      ['0','1'].include?(a[16]) && ['0','1'].include?(a[17])
    return nil unless [3,5,8,9,10,11,12,13,14,15,18].all?{|i| a[i] =~ /\A[0-9]{1,16}\z/}
    lease,offer,owner,host,map,event,x,y,troop,seq,last =
      [3,5,8,9,10,11,12,13,14,15,18].map{|i| a[i].to_i}
    return nil unless [lease,offer,seq,last].all?{|v| (0..MAX_SEQ).include?(v)} &&
      [owner,host,map,event,troop].all?{|v| (0..999999).include?(v)} &&
      [x,y].all?{|v| (0..99999).include?(v)}
    {:lease=>lease,:phase=>a[4],:offer=>offer,:owner=>owner,:host=>host,
      :map=>map,:event=>event,:x=>x,:y=>y,:troop=>troop,:seq=>seq,
      :paused=>a[17]=='1',:bag_ready=>a[16]=='1',:last_offer=>last,:outcome=>a[19]}
  rescue IOError,SystemCallError
    nil
  end

  def self.reset
    @lease_id = nil
    @owner = nil
    @map = nil
    @event = nil
    @troop = nil
    @origin = nil
    @queue = []
    @pending = nil
    @acked_seq = 0
    @native_active = false
    @disabled = false
    @native_began = nil
    @ending_at = nil
    @end_acked = false
    @last_stats = nil
    @last_periodic = nil
    @action_in_flight = nil
    @join = nil
    @ignored_offer = nil
    @remote_item_pending=nil;@host_item_depth=0
    @remote_input=nil;@input_id=0;@victory=nil;@reward_gold=0;@reward_roll=false;@gold_done=false;@host_final_bag=nil;@recording_gold=false;@joined_paused=false;@escape=nil;@escaped_lane=nil;@host_escape_ratio=nil;@host_escape_preemptive=false;@death=nil;@partial=nil;@owner_transition=nil;@owner_departure=nil;@owner_escape_ratio=nil;@owner_escape_preemptive=false;@owner_rejoin_retry_at=nil
  end

  def self.disable(reason)
    log('REVERSE_OBSERVATION_DISABLED',@lease_id,reason)
    @disabled = true
    @native_active = false
    @queue.clear
    @pending = nil
    @action_in_flight = nil
    false
  end

  def self.active?
    @native_active && !@disabled
  end

  def self.before_native_start?
    !!eligible_local
  end

  def self.reviewed_tier1_single_start?
    enemy=$game_troop && $game_troop.members[0]
    $game_switches && !$game_switches[6] && !$game_switches[72] && enemy && !enemy.hidden? &&
      enemy.hp==300 && enemy.mhp==300 && enemy.mp==400 && enemy.mmp==400
  rescue StandardError
    false
  end

  def self.reviewed_t8_start?
    enemy=$game_troop && $game_troop.members[0]
    $game_switches && !$game_switches[6] && !$game_switches[72] && enemy && !enemy.hidden? &&
      enemy.hp==600 && enemy.mhp==600 && enemy.mp==50 && enemy.mmp==50
  rescue StandardError
    false
  end

  def self.begin_native
    p = eligible_local
    return unless p && $game_map && $game_troop && $game_party &&
      $game_map.map_id == p[:map] && $game_troop.troop.id == p[:troop] &&
      native_multi_enemy_roster?(p[:map],p[:event],p[:troop])
    return if p[:troop]==65 && !reviewed_tier1_single_start?
    return if p[:troop]==8 && !reviewed_t8_start?
    actors = $game_party.battle_members
    a = $game_party.leader
    return unless actors.length == 1 && a && actors[0].equal?(a) &&
      a.id.is_a?(Integer) && (1..999999).include?(a.id) && a.alive?
    return if @lease_id == p[:lease_id] # never restart same lease observation
    reset
    @lease_id = p[:lease_id]
    @owner = a.id
    @map,@event,@troop = p[:map],p[:event],p[:troop]
    @native_active = true
    @native_began = Time.now
    # Capture start stats immediately at actual native battle_start, even if
    # fresh reverse-status has not arrived yet. Dispatch the fixed origin later.
    enqueue(:start, ['start'])
    capture_stats(:initial_stats)
    log('REVERSE_NATIVE_START_CAPTURED',@lease_id,@map,@event,@troop,@owner)
  rescue StandardError => e
    disable('start '+e.class.to_s)
  end

  def self.enqueue(tag, fields)
    return false if @disabled || !@lease_id
    if tag == :periodic_stats && !@queue.empty? && @queue[-1][0] == :periodic_stats
      @queue[-1] = [tag,fields]
      return true
    end
    return disable('queue_limit') if @queue.length >= MAX_QUEUE
    @queue << [tag,fields]
    true
  end

  # Numeric rows are the exact existing bounded stats wire format.
  # Reject unsupported values; do not mutate or approximate the native battler.
  def self.row(b, actor)
    id = actor ? b.id : b.enemy_id
    index,hp,mhp,mp,mmp,tp = b.index,b.hp,b.mhp,b.mp,b.mmp,b.tp
    vals = [id,index,hp,mhp,mp,mmp]
    raise 'unsupported noninteger HP/MP/id data' unless vals.all?{|v| v.is_a?(Integer)}
    # Native Game_Battler.init_tp uses rand*25, so legitimate TP is
    # fractional. Match the legacy integer observation wire (to_i), not
    # the underlying native value. Never change the actual battler.
    raise 'unsupported TP' unless tp.is_a?(Numeric) && tp.to_f.finite? && (0..100).include?(tp)
    raise 'unsupported battler bounds' unless (1..999999).include?(id) &&
      (0..63).include?(index) && (1..999999999).include?(mhp) &&
      (0..mhp).include?(hp) && (0..999999999).include?(mmp) &&
      (0..mmp).include?(mp)
    vals << tp.to_i
    ap = 0
    if defined?(ATB::MAX_AP) && ATB::MAX_AP.to_f > 0 && b.respond_to?(:ap)
      # Wire AP is normalized to permille as in the old host observation;
      # no write to native ATB, no random numbers.
      ap = [[((b.ap.to_f / ATB::MAX_AP.to_f)*1000).round,0].max,1000].min
    end
    (vals+[ap]).join(',')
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
  def self.capture_stats(tag)
    return false unless active?
    actors = $game_party.battle_members
    enemies = $game_troop.members
    ids = owner_departed? ? [@join[:candidate][:id]] : (@join && @join[:inserted] ? [@owner,@join[:candidate][:id]] : [@owner])
    return disable('unsupported_roster') unless actors.map{|b| b.id} == ids && enemies.length <= 8 &&
      native_multi_enemy_roster?(@map,@event,@troop)
    aa = actors.map{|b| row(b,true)}
    ee = enemies.map{|b| row(b,false)}
    fields = ['stats',aa.empty? ? '-' : aa.join('|'),ee.empty? ? '-' : ee.join('|')]
    icons=native_status_icons(actors,enemies);fields << icons if icons
    return true if tag == :periodic_stats && fields == @last_stats
    @last_stats = fields
    enqueue(tag,fields)
  rescue StandardError => e
    disable('stats '+e.class.to_s)
  end

  def self.periodic
    return unless active? && !join_holding?
    now = Time.now
    return if @last_periodic && now - @last_periodic < PERIOD
    @last_periodic = now
    capture_stats(:periodic_stats)
  rescue StandardError => e
    disable('periodic '+e.class.to_s)
  end

  # Capture the subject and selected item before native execution because
  # execution may clear current_action. Only report after successful return;
  # if the native end is reached inside execution, flush exactly once there.
  def self.action_before(subject)
    return nil unless active? && subject && !@action_in_flight
    action = subject.current_action if subject.respond_to?(:current_action)
    return nil unless action && action.item
    side = subject.actor? ? 'actor' : 'enemy'
    id = side == 'actor' ? subject.id : subject.enemy_id
    item = action.item.id
    return disable('action_bounds') unless id.is_a?(Integer) && item.is_a?(Integer) &&
      (1..999999).include?(id) && (1..999999).include?(item)
    allowed=owner_departed? ? [@join[:candidate][:id]] : ([@owner]+(action_enabled? && @join ? [@join[:candidate][:id]] : []))
    return disable('unexpected_actor') if side == 'actor' && !allowed.include?(id)
    @action_in_flight = ['action',side,id,item]
  rescue StandardError => e
    disable('action_before '+e.class.to_s)
    nil
  end

  def self.action_after(token)
    return unless token && @action_in_flight.equal?(token)
    @action_in_flight = nil
    return unless active?
    if enqueue(:action,token)
      if @remote_item_pending && @remote_item_pending[:used] && token==['action','actor',@remote_item_pending[:actor].id,1]
        raise 'duplicate native item action' if @remote_item_pending[:action_token]
        @remote_item_pending[:action_token]=token
      end
      capture_stats(:action_stats)
      log('REVERSE_NATIVE_ACTION_CAPTURED',@lease_id,*token[1..3])
    end
  rescue StandardError => e
    disable('action_after '+e.class.to_s)
  end

  def self.action_discard(token)
    @action_in_flight = nil if token && @action_in_flight.equal?(token)
  end

  def self.before_end(result)
    return unless active?
    return join_fatal('native battle ended before item proof ACK') if @remote_item_pending
    return disable('invalid native result') unless [0,1,2].include?(result)
    action_after(@action_in_flight) if @action_in_flight
    if owner_departed? && result==0
      capture_host_only_pre_end
    elsif owner_departed? && result!=0
      raise 'unproven host-only native terminal' unless host_only_terminal_enabled? && @owner_departure[:terminal_result]==result && @owner_departure[:proof_queued]
      # Pre-defeat collected exact HP0; escape report collected original roll.
      # No post-cleanup stats may interleave the exact next end.
    elsif result==0 && @partial && partial_enabled?
      capture_partial_pre_end
    else
      capture_stats(:final_stats)
    end
  rescue StandardError => e
    disable('before_end '+e.class.to_s)
  end

  def self.after_end(result)
    return join_fatal('joined native end observation missing') if action_enabled? && @join && @join[:stage]==:confirmed && !active?
    return unless active?
    return disable('invalid native result') unless [0,1,2].include?(result)
    enqueue(:end,['end',result])
    @native_active = false
    @ending_at = Time.now unless @disabled
    log('REVERSE_NATIVE_END_CAPTURED',@lease_id,result)
    if action_enabled? && @join && @join[:stage]==:confirmed
      if owner_departed?
        result==0 ? prepare_host_only_victory : prepare_host_only_nonvictory(result)
      elsif parity_death_enabled? && result==2
        prepare_reverse_death
      elsif partial_enabled? && result==0 && @partial
        prepare_partial_victory
      else
        prepare_victory(result)
      end
    end
  rescue StandardError => e
    disable('after_end '+e.class.to_s)
  end

  def self.receipt
    return unless @pending
    path = File.join(IPC,'reverse-receipt.tsv')
    raw = File.open(path,'rb'){|f| f.read(513)}
    return unless raw && raw.bytesize <= 512 && raw[-1,1] == "\n"
    a = raw.strip.split("\t",3)
    return unless a.length >= 2 && a[0] == @pending[:req]
    if @pending[:control]
      tag=@pending[:tag];@pending=nil
      join_control_receipt(tag,a[1])
      return
    end
    # The observer never retries a possibly committed event under a new ID.
    # An unexpected ACK or server rejection disables only this optional lane.
    return disable('receipt '+a[1].to_s) unless a[1] == 'changed'
    @acked_seq = @pending[:seq]
    tag = @pending[:tag]
    @pending = nil
    @end_acked = true if tag == :end
    @death[:proof_seq]=@acked_seq if tag==:defeat_proof && @death
    @partial[:proof_seq]=@acked_seq if tag==:partial_victory_proof && @partial
    @owner_departure[:proof_seq]=@acked_seq if [:host_only_victory_proof,:host_only_defeat_proof].include?(tag) && @owner_departure
    log('REVERSE_OBSERVATION_ACK',@lease_id,@acked_seq,tag)
  rescue IOError,SystemCallError
    nil
  end

  # Publish a complete command file; the bridge can see the previous file,
  # no file, or the new file, but never a partially written set of TSV rows.
  def self.write_reverse_command(payload)
    path=File.join(IPC,'reverse-command.tsv');tmp=path+'.owner.tmp'
    File.open(tmp,'wb'){|fp|fp.write(payload);fp.flush}
    File.delete(path) if File.exist?(path)
    File.rename(tmp,path)
  ensure
    begin;File.delete(tmp) if tmp && File.exist?(tmp);rescue IOError,SystemCallError;end
  end

  def self.pump
    return if @disabled || !@lease_id
    receipt
    return if @disabled
    if @pending
      if Time.now - @pending[:at] > RECEIPT_WAIT
        if @pending[:control]
          tag=@pending[:tag];@pending=nil
          join_control_timeout(tag)
          return
        end
        return disable('receipt_timeout')
      end
      return
    end
    return if @queue.empty? || @end_acked
    s = read_status
    unless s
      return disable('start_status_timeout') if @acked_seq == 0 &&
        @native_began && Time.now - @native_began > START_WAIT
      return
    end
    return if s[:paused]
    expected_host=@join && @join[:candidate] && @join[:permit] ? @join[:candidate][:id] : 0
    if @escaped_lane && s[:phase]=='escape_committed' && s[:offer]==@escaped_lane[:offer]
      expected_host=@escaped_lane[:actor]
    end
    same = s[:lease] == @lease_id && s[:map] == @map && s[:event] == @event &&
      s[:troop] == @troop && s[:owner] == @owner && s[:host] == expected_host
    unless same
      return disable('lease changed') if @acked_seq > 0
      return disable('start_lease_timeout') if Time.now - @native_began > START_WAIT
      return
    end
    tag,fields = @queue[0]
    if tag == :start
      unless s[:phase] == 'available' && s[:seq] == 0 && s[:offer] == 0
        return disable('start_not_available') if Time.now - @native_began > START_WAIT
        return
      end
      @origin = [s[:map],s[:x],s[:y]]
      fields = ['start',@troop]+@origin+[@owner]
    else
      phases=@join && @join[:permit] ? ['permitted','joined','owner_departed'] : ['watching','offered','escrowed','escape_committed']
      return unless phases.include?(s[:phase]) && s[:seq] >= @acked_seq
      return disable('unexpected remote seq') if s[:seq] != @acked_seq
      return disable('origin changed') unless @origin == [s[:map],s[:x],s[:y]]
    end
    seq = @acked_seq + 1
    if @remote_item_pending && tag==:action && fields.equal?(@remote_item_pending[:action_token])
      @remote_item_pending[:action_seq]=seq
    end
    return disable('seq limit') unless (1..MAX_SEQ).include?(seq)
    @counter += 1
    # No rand/SecureRandom: observer must not consume the game's RNG stream.
    req = 'R'+@nonce+'Q'+@counter.to_s(36)
    line = ([req,'reverse_observe',@lease_id,seq]+fields).join("\t")+"\n"
    return disable('frame limit') if req.bytesize > 32 || line.bytesize > 4096
    write_reverse_command(line)
    @queue.shift
    @pending = {:req=>req,:seq=>seq,:tag=>tag,:at=>Time.now}
    log('REVERSE_OBSERVATION_SENT',@lease_id,seq,tag)
  rescue StandardError => e
    disable('pump '+e.class.to_s)
  end

  # End observation is useful but optional. Allow <=3 seconds for its
  # actual ACK before original solo settlement. A missing/stale lane can
  # never reject, cancel, or deadlock the ordinary native guest result.
  def self.defer_finish?(s)
    return true if action_enabled? && @join && @join[:permit]
    return false unless s && s[:id] == @lease_id && @ending_at && !@disabled && !@end_acked
    pump
    return false if @disabled || @end_acked
    if Time.now - @ending_at >= END_WAIT
      disable('end_flush_deadline')
      return false
    end
    true
  rescue StandardError => e
    disable('finish_gate '+e.class.to_s)
    false
  end

  # Loader sorts reverse_owner before solo. Install this optional bounded
  # gate at DataManager.init when all modules have finished loading.
  def self.install_finish_gate
    return unless defined?(BS2CoopSolo) && BS2CoopSolo.respond_to?(:finish_native)
    class << BS2CoopSolo
      unless method_defined?(:bs2_reverse_owner_orig_finish_native)
        alias_method :bs2_reverse_owner_orig_finish_native,:finish_native
        def finish_native(s)
          return if BS2CoopReverseOwner.defer_finish?(s)
          bs2_reverse_owner_orig_finish_native(s)
        end
      end
    end
  rescue StandardError => e
    log('REVERSE_FINISH_GATE_ERROR',e.class)
  end
end

if defined?(DataManager) && DataManager.respond_to?(:init)
  class << DataManager
    alias_method :bs2_reverse_owner_orig_init,:init
    def init(*args,&block)
      r = bs2_reverse_owner_orig_init(*args,&block)
      BS2CoopReverseOwner.install_finish_gate
      r
    end
  end
end
if defined?(BattleManager)
  class << BattleManager
    if method_defined?(:battle_start)
      alias_method :bs2_reverse_owner_orig_start,:battle_start
      def battle_start(*args,&block)
        r = bs2_reverse_owner_orig_start(*args,&block)
        BS2CoopReverseOwner.begin_native
        r
      end
    end
    if method_defined?(:battle_end)
      alias_method :bs2_reverse_owner_orig_end,:battle_end
      def battle_end(result,*args,&block)
        BS2CoopReverseOwner.before_end(result)
        r = bs2_reverse_owner_orig_end(result,*args,&block)
        BS2CoopReverseOwner.after_end(result)
        r
      end
    end
  end
end
if defined?(Scene_Base) && Scene_Base.method_defined?(:update_basic)
  class Scene_Base
    alias_method :bs2_reverse_owner_orig_basic,:update_basic
    def update_basic(*args,&block)
      r = bs2_reverse_owner_orig_basic(*args,&block)
      BS2CoopReverseOwner.pump
      r
    end
  end
end
if defined?(Scene_Battle)
  class Scene_Battle
    if method_defined?(:update)
      alias_method :bs2_reverse_owner_orig_update,:update
      def update(*args,&block)
        BS2CoopReverseOwner.spectator_tick(self)
        if BS2CoopReverseOwner.joined_network_blocked?
          Scene_Base.instance_method(:update_basic).bind(self).call
          return
        end
        if BS2CoopReverseOwner.remote_holding?
          Scene_Base.instance_method(:update_basic).bind(self).call
          BS2CoopReverseOwner.remote_tick(self)
          return
        end
        if BS2CoopReverseOwner.join_holding? || BS2CoopReverseOwner.begin_join_hold(self,'update')
          Scene_Base.instance_method(:update_basic).bind(self).call
          BS2CoopReverseOwner.join_tick(self)
          return
        end
        return if BS2CoopReverseOwner.release_dead_reverse_input(self)
        if @bs2_reverse_deferred_party_selection
          @bs2_reverse_deferred_party_selection=false
          bs2_reverse_owner_orig_party_selection
          return
        end
        r = bs2_reverse_owner_orig_update(*args,&block)
        BS2CoopReverseOwner.periodic
        r
      end
    end
    if method_defined?(:start_party_command_selection)
      alias_method :bs2_reverse_owner_orig_party_selection,:start_party_command_selection
      def start_party_command_selection(*args,&block)
        if BS2CoopReverseOwner.join_holding? || BS2CoopReverseOwner.begin_join_hold(self,'party_selection')
          @bs2_reverse_deferred_party_selection=true
          return
        end
        bs2_reverse_owner_orig_party_selection(*args,&block)
      end
    end
    if method_defined?(:execute_action)
      alias_method :bs2_reverse_owner_orig_execute,:execute_action
      def execute_action(*args,&block)
        token = BS2CoopReverseOwner.action_before(@subject)
        r = bs2_reverse_owner_orig_execute(*args,&block)
        BS2CoopReverseOwner.action_after(token)
        r
      ensure
        BS2CoopReverseOwner.action_discard(token)
      end
    end
  end
end
BS2CoopReverseOwner.log('HOOK installed')

# PRIVATE JOIN IMPLEMENTATION. No host controls, item actions, battle end
# settlement or automatic resumption after joined. This slice proves exact
# native roster handoff only; held/confirmed joined scenes must not advance.
module BS2CoopReverseOwner
  JOIN_WAIT = 8.0
  CLEAN_FIELDS = [:@state_turns,:@state_steps,:@state_frames,:@buff_turns]

  def self.join_holding?
    !!@join && !(action_enabled? && @join[:stage]==:confirmed)
  end

  def self.join_frozen?
    @join && [:confirmed,:fatal].include?(@join[:stage])
  end

  # Diagnostic reasons only, no relaxed safety checks. Log only during a
  # real active escrow offer and rate-limit repeated window-state paths.
  def self.safe_boundary_reasons(scene)
    reasons=[]
    reasons<<'inactive' unless active?
    reasons<<'not_native_scene' unless SceneManager.scene_is?(Scene_Battle) && SceneManager.scene.equal?(scene)
    reasons<<'not_in_battle' unless $game_party.in_battle
    reasons<<'message_busy' if $game_message.busy?
    reasons<<'troop_interpreter' if $game_troop.interpreter.running?
    reasons<<'scene_changing' if scene.send(:scene_changing?)
    reasons<<'forced_action' if BattleManager.respond_to?(:action_forced?) && BattleManager.action_forced?
    reasons<<'action_in_flight' if @action_in_flight
    windows=[:@actor_command_window,:@party_command_window,:@enemy_window,:@actor_window,:@skill_window,:@item_window]
    active_windows=windows.select{|iv| w=scene.instance_variable_get(iv);w && w.active}
    reasons<<('active_windows='+active_windows.join(',')) unless active_windows.empty?
    ss=scene.instance_variable_get(:@spriteset)
    reasons<<'animation' if ss && ss.respond_to?(:animation?) && ss.animation?
    subject=scene.instance_variable_get(:@subject)
    reasons<<('subject_action='+((subject.respond_to?(:id) ? subject.id : (subject.respond_to?(:enemy_id) ? subject.enemy_id : 0)).to_s)) if subject && subject.respond_to?(:current_action) && subject.current_action && subject.current_action.item
    selected=BattleManager.actor
    reasons<<('selected_action='+selected.id.to_s) if selected && selected.respond_to?(:input) && selected.input && selected.input.item
    owner=$game_party.battle_members.find{|a|a.id==@owner}
    reasons<<'owner_absent_or_dead' unless owner && owner.alive?
    reasons<<'troop_dead' if $game_troop.all_dead?
    reasons
  rescue StandardError=>e
    ['check_error='+e.class.to_s]
  end

  def self.safe_boundary?(scene)
    safe_boundary_reasons(scene).empty?
  end

  def self.boundary_wait_log(s,source,reasons)
    key=[s[:offer],source,reasons.join('|')]
    now=Time.now
    @boundary_logs||={}
    last=@boundary_logs[key]
    return if last && now-last<1.5
    @boundary_logs.clear if @boundary_logs.length>32
    @boundary_logs[key]=now
    log('REVERSE_JOIN_WAIT_BOUNDARY',@lease_id,s[:offer],source,key[2])
  end

  def self.snapshot_battler(b)
    [b.object_id,b.hp,b.mp,b.tp,b.respond_to?(:ap) ? b.ap : nil,
      b.instance_variable_get(:@states).dup,b.instance_variable_get(:@buffs).dup,
      CLEAN_FIELDS.map{|k| v=b.instance_variable_get(k);v.nil? ? nil : v.dup}]
  end

  def self.native_snapshot
    owner=$game_party.battle_members.find{|a|a.id==@owner}
    raise 'native owner absent' unless owner
    {:troop=>$game_troop.object_id,:party=>$game_party.object_id,
      :actor_table=>$game_actors.object_id,:data_table=>$data_actors.object_id,
      :owner=>snapshot_battler(owner),
      :enemies=>$game_troop.members.map{|b|snapshot_battler(b)},
      :bag=>BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)}
  end

  def self.same_native?(j)
    native_snapshot==j[:baseline]
  rescue StandardError
    false
  end

  def self.begin_join_hold(scene,source='unknown')
    return false unless ENV['BS2_REVERSE_JOIN_PRIVATE']=='1' && active? && !@join
    s=read_status
    return false unless s && s[:phase]=='escrowed' && s[:offer]>0 && s[:offer]!=@ignored_offer
    reasons=[]
    reasons<<'paused' if s[:paused]
    reasons<<'lease_or_owner' unless s[:lease]==@lease_id && s[:owner]==@owner
    reasons<<'encounter' unless s[:map]==@map && s[:event]==@event && s[:troop]==@troop
    reasons<<'origin' unless @origin==[s[:map],s[:x],s[:y]]
    reasons<<'bag_not_ready' unless s[:bag_ready]
    reasons<<'host_actor_already_reserved' unless s[:host]==0
    reasons+=safe_boundary_reasons(scene)
    reasons<<'all_members' unless $game_party.all_members.map{|a|a.id}==[@owner]
    reasons<<'battle_members' unless $game_party.battle_members.map{|a|a.id}==[@owner]
    reasons<<'roster_capacity' unless $game_party.max_battle_members>=2
    unless reasons.empty?
      boundary_wait_log(s,source,reasons)
      return false
    end
    @join={:offer=>s[:offer],:stage=>:drain,:at=>Time.now,:scene=>scene,:baseline=>native_snapshot,
      :ready_sent=>false,:permit=>false,:inserted=>false,:candidate=>nil}
    log('REVERSE_JOIN_SAFE_BOUNDARY',@lease_id,s[:offer],$game_troop.object_id,
      $game_troop.members.map{|e|[e.object_id,e.hp,e.respond_to?(:ap) ? e.ap : 0].join(':')}.join(','))
    true
  rescue StandardError=>e
    @join=nil
    log('REVERSE_JOIN_BOUNDARY_ERROR',e.class)
    false
  end

  def self.join_number(v,lo,hi)
    raise 'bad numeric field' unless v && v=~/\A[0-9]{1,16}\z/
    n=v.to_i
    raise 'numeric field out of bounds' unless (lo..hi).include?(n)
    n
  end

  def self.read_escrow_file(name,magic,offer,limit)
    path=File.join(IPC,name)
    return nil if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f|f.read(limit+1)}
    return nil unless raw && raw.bytesize<=limit && raw[-1,1]=="\n" && raw.ascii_only?
    lines=raw.split("\n");h=lines.shift.to_s.split("\t",-1)
    return nil unless h[0,3]==[magic,'online','2'] && h[3]==@lease_id.to_s && h[4]==offer.to_s
    [h,lines]
  rescue IOError,SystemCallError
    nil
  end

  def self.read_escrow_bag(offer)
    d=read_escrow_file('reverse-bag-state.tsv','BS2REVBAG1',offer,65536)
    return nil unless d
    h,rows=d
    raise 'bad bag header' unless h.length==6
    bag=BS2CoopGuestInventory.empty
    bag[:gold]=join_number(h[5],0,999999999)
    raise 'too many escrow entries' if rows.length>2048
    rows.each do |line|
      a=line.split("\t",-1)
      raise 'bad bag row' unless a.length==3 && BS2CoopGuestInventory::CODES.has_key?(a[0])
      kind=BS2CoopGuestInventory::CODES[a[0]]
      id=join_number(a[1],1,999999);n=join_number(a[2],1,999999)
      raise 'duplicate bag row' if bag[kind].has_key?(id)
      db=kind==:item ? $data_items : (kind==:weapon ? $data_weapons : $data_armors)
      raise 'unknown escrow item' unless db[id]
      bag[kind][id]=n
    end
    raise 'invalid escrow bag' unless BS2CoopGuestInventory.valid?(bag)
    bag
  end

  def self.parse_skill_ids(values)
    raise 'too many skills' if values.length>128
    ids=values.map{|v|join_number(v,1,999999)}
    raise 'invalid sorted unique skill IDs' unless ids==ids.uniq.sort && ids.all?{|id|$data_skills[id]}
    ids
  end

  def self.read_escrow_profile(offer)
    d=read_escrow_file('reverse-character-state.tsv','BS2REVCHAR1',offer,4096)
    return nil unless d
    h,rows=d
    raise 'bad profile header' unless h.length==12
    fields=BS2CoopGuestCharacter::FIELDS
    bounds=[[1,999999],[1,999999],[1,999],[0,MAX_SEQ],[1,999999999],[0,999999999],[0,100]]
    char={}
    fields.each_with_index{|k,i|char[k]=join_number(h[5+i],*bounds[i])}
    raise 'missing local template/class' unless $data_actors[char[:template]] && $data_classes[char[:class_id]]
    char[:equips]=[];f={}
    rows.each do |line|
      a=line.split("\t",-1)
      case a[0]
      when 'C'
        raise 'bad gear row' unless f.empty? && a.length==4 && char[:equips].length<16 &&
          join_number(a[1],0,15)==char[:equips].length && BS2CoopGuestCharacter::CODES.has_key?(a[2])
        kind=BS2CoopGuestCharacter::CODES[a[2]]
        id=join_number(a[3],kind==:none ? 0 : 1,kind==:none ? 0 : 999999)
        raise 'unknown gear item' if kind!=:none && !BS2CoopGuestCharacter.item_for(kind,id)
        char[:equips]<<[char[:equips].length,kind,id]
      when 'P'
        raise 'bad params row' unless a.length==9 && !f.has_key?(:params)
        f[:params]=a[1..-1].map{|v|join_number(v,0,999999999)}
      when 'S'
        raise 'duplicate skills' if f.has_key?(:skills)
        f[:skills]=parse_skill_ids(a[1..-1])
      when 'L'
        raise 'duplicate learned' if f.has_key?(:learned)
        f[:learned]=parse_skill_ids(a[1..-1])
      when 'F'
        raise 'bad fidelity row' unless a.length==4 && a[3]=='1' && !f.has_key?(:clean)
        f[:attack]=join_number(a[1],1,999999);f[:guard]=join_number(a[2],1,999999);f[:clean]=true
        raise 'unknown attack/guard skill' unless $data_skills[f[:attack]] && $data_skills[f[:guard]]
      else
        raise 'unsupported profile row'
      end
    end
    raise 'complete typed fidelity required' unless f.keys.sort==[:attack,:clean,:guard,:learned,:params,:skills].sort &&
      f[:params][0]>0 && char[:hp]<=f[:params][0] && char[:mp]<=f[:params][1] &&
      (f[:learned]-f[:skills]).empty?
    {:character=>char,:fidelity=>f}
  end

  # No unsupported persistent modifiers are transported. Deny rather than
  # infer raw param_plus from derived values or copy opaque engine state.
  def self.clean_actor?(a)
    return false unless a && a.alive? &&
      a.instance_variable_get(:@param_plus)==[0]*8 &&
      a.instance_variable_get(:@states)==[] &&
      a.instance_variable_get(:@buffs)==[0]*8
    return false unless CLEAN_FIELDS.all?{|iv|v=a.instance_variable_get(iv);v.nil? || v.empty?}
    actions=a.instance_variable_get(:@actions)
    return false unless actions.nil? || actions.empty?
    seals=a.instance_variable_get(:@skill_seal)
    return false unless seals.nil? || seals.empty?
    partners=a.instance_variable_get(:@partners)
    return false unless partners.nil? || (partners.is_a?(Array) && partners.compact.empty?)
    parent=a.instance_variable_get(:@parent_id)
    return false unless parent.nil? || parent==0
    return false if a.respond_to?(:spirit?) && a.spirit?
    return false if a.respond_to?(:chanting?) && a.chanting?
    return false unless [a.hp,a.mp,a.tp].all?{|v|v.is_a?(Numeric) && v.to_f.finite? && v.to_i==v}
    true
  rescue StandardError
    false
  end

  def self.capture_profile(a,template)
    raise 'unsupported non-clean actor' unless clean_actor?(a)
    char=BS2CoopGuestCharacter.capture(a,template)
    learned=a.instance_variable_get(:@skills)
    raise 'invalid raw learned skill list' unless learned.is_a?(Array) &&
      learned.length<=128 && learned.all?{|i|i.is_a?(Integer) && $data_skills[i]}
    learned=learned.sort
    raise 'duplicate learned skills' unless learned==learned.uniq
    effective=a.skills
    raise 'invalid effective skills' unless effective && effective.length<=128 &&
      effective.all?{|v|v && v.id.is_a?(Integer) && $data_skills[v.id]}
    ids=effective.map{|v|v.id}.sort
    raise 'duplicate effective skills' unless ids==ids.uniq
    params=(0..7).map{|i|a.param(i)}
    raise 'noninteger native params' unless params.all?{|v|v.is_a?(Integer) && (0..999999999).include?(v)}
    attack=a.attack_skill_id;guard=a.guard_skill_id
    raise 'invalid native attack/guard' unless attack.is_a?(Integer) && guard.is_a?(Integer) &&
      $data_skills[attack] && $data_skills[guard]
    {:character=>char,:fidelity=>{:params=>params,:skills=>ids,:learned=>learned,
      :attack=>attack,:guard=>guard,:clean=>true}}
  end

  # Build off-party in temporary LOCAL containers. No remote serialization.
  # Native character/equip methods may consult party inventory; temporary
  # escrow bag ensures the live guest bag/actor registry is never changed.
  def self.prepare_clone(profile,bag,j)
    char=profile[:character];f=profile[:fidelity]
    id=$data_actors.length
    raise 'runtime actor id unavailable' unless (1..999999).include?(id) && id!=@owner && !$data_actors[id]
    registry=$game_actors.instance_variable_get(:@data)
    raise 'actor registry not safe' unless registry.is_a?(Array) && !registry[id]
    original_data=$data_actors;original_actors=$game_actors;original_party=$game_party
    original_temp=$game_temp;original_message=$game_message
    map_refresh=$game_map.instance_variable_get(:@need_refresh)
    data=Marshal.load(Marshal.dump(original_data[char[:template]]))
    raise 'unsupported initial level' unless char[:level]<=data.max_level
    data.id=id;data.class_id=char[:class_id];data.initial_level=char[:level]
    clone=nil
    begin
      $data_actors=original_data.dup;$data_actors[id]=data
      $game_actors=Game_Actors.new
      $game_party=Game_Party.new
      $game_temp=Game_Temp.new;$game_message=Game_Message.new
      BS2CoopGuestInventory.apply_party(bag)
      clone=$game_actors[id]
      raise 'local clone creation failed' unless clone && clone.id==id
      $game_party.instance_variable_set(:@actors,[id])
      raise 'native template slot binding failed' unless bind_clone_slots(clone,char[:template])
      raise 'native exact gear slot count differs' unless clone.equip_slots.length==char[:equips].length
      raise 'native character apply failed' unless BS2CoopGuestCharacter.apply(clone,char,true)
      current=clone.instance_variable_get(:@skills).dup
      (current-f[:learned]).each{|sid|clone.forget_skill(sid)}
      (f[:learned]-current).each{|sid|clone.learn_skill(sid)}
      # Native voice ID is initialized from runtime id, use typed base
      # template rather than an absent custom runtime actor voice.
      clone.instance_variable_set(:@voice_id,char[:template]) if clone.instance_variable_defined?(:@voice_id)
      raise 'reconstructed host profile differs' unless capture_profile(clone,char[:template])==profile
    ensure
      $data_actors=original_data;$game_actors=original_actors;$game_party=original_party
      $game_temp=original_temp;$game_message=original_message
      $game_map.instance_variable_set(:@need_refresh,map_refresh)
    end
    raise 'original guest native state changed during preparation' unless same_native?(j)
    log('REVERSE_CLONE_PROFILE_EXACT',@lease_id,j[:offer],id)
    {:id=>id,:data=>data,:actor=>clone,:profile=>profile,:bag=>bag}
  end

  def self.profile_rows(profile)
    c=profile[:character];f=profile[:fidelity]
    rows=c[:equips].map{|slot,kind,id|['C',slot,BS2CoopGuestCharacter::CODES.keys.find{|k|BS2CoopGuestCharacter::CODES[k]==kind},id]}
    rows+=[['P']+f[:params],['S']+f[:skills],['L']+f[:learned],['F',f[:attack],f[:guard],1]]
    rows
  end

  def self.send_control(tag,fields,rows=[])
    return false unless @join && !@pending && @queue.empty?
    @counter+=1
    req='R'+@nonce+'Q'+@counter.to_s(36)
    payload=([req]+fields).join("\t")+"\n"+rows.map{|r|r.join("\t")+"\n"}.join
    limit=[:escape_report,:settle_host,:settle_guest,:partial_reward_host,:partial_reward_guest,:partial_death_finish,:owner_escape_report,:owner_rejoin_prepare,:host_only_finish,:host_only_owner_confirm].include?(tag) ? 65536 : 4096
    raise 'control frame bound exceeded' if req.bytesize>32 || payload.bytesize>limit
    write_reverse_command(payload)
    @pending={:req=>req,:tag=>tag,:at=>Time.now,:control=>true}
    log('REVERSE_JOIN_CONTROL_SENT',@lease_id,@join[:offer],tag)
    true
  rescue StandardError=>e
    join_fatal('control send uncertain '+e.class.to_s)
    false
  end

  def self.join_control_receipt(tag,status)
    return unless @join
    # Only the single exact idempotent ACK retry may return unchanged.
    # Never infer a successful action, staging or join from a lost receipt.
    if tag==:settle_ack && status=='unchanged' && @victory && @victory[:ack_uncertain] && @victory[:ack_attempts]==2
      @victory[:settle_ack]=true
      log('REVERSE_VICTORY_ACK_REPLAY_RECEIPT',@lease_id,@join[:offer])
      return
    end
    if [:owner_escape_intent,:owner_rejoin_prepare].include?(tag) && @owner_transition && status=='rejected'
      return release_owner_transition('reservation rejected')
    end
    if [:partial_reward_host,:partial_reward_guest,:partial_death_finish].include?(tag) && @partial && status!='changed'
      if tag==:partial_death_finish && status=='rejected'
        @partial[:explicit_rejected]=true;@join[:stage]=:partial_rejected
      elsif status=='unchanged' && @partial[:uncertain_tag]==tag
        # Reconcile the exact immutable staging bit, never repeat a reward.
      else
        join_fatal('partial control rejected '+tag.to_s)
      end
      return
    end
    if status!='changed'
      if status=='rejected' && tag==:settle_guest && @death && @victory && @victory[:result]==2
        # Explicit rejection is not an uncertain receipt. Hold until the
        # exact server status proves that no guest part/commit exists; only
        # then may the retained local pre-common snapshot be restored.
        @join[:stage]=:death_rejected
        @death[:explicit_rejected]=true
        return
      end
      if tag==:ready_accept
        # Explicit server rejection means no permit was granted by this
        # command. No clone is registered and the guest can resume.
        return release_join('ready rejected')
      elsif tag==:ready_deny
        return release_join('deny rejected')
      end
      return join_fatal('control rejected '+tag.to_s)
    end
    case tag
    when :ready_accept
      @join[:stage]=:await_permit
    when :ready_deny
      release_join('fidelity denied')
    when :join_apply
      # Server observes a separate synthetic join event seq+1 only after
      # exact native two-actor stats proof. No replay into the host lane.
      @acked_seq+=1
      @join[:stage]=:await_joined
    else
      action_control_receipt(tag,status)
    end
  end

  def self.join_control_timeout(tag)
    return release_join('denial receipt timeout') if tag==:ready_deny
    if tag==:host_only_escape_report
      return join_fatal('host-only native escape receipt uncertain')
    end
    if [:host_only_finish,:host_only_owner_confirm].include?(tag) && @owner_departure
      @owner_departure[:uncertain_tag]=tag
      log('REVERSE_HOST_ONLY_STAGE_RECEIPT_LOST',@lease_id,@join[:offer],tag)
      return
    end
    if [:partial_reward_host,:partial_reward_guest,:partial_death_finish].include?(tag) && @partial
      @partial[:uncertain_tag]=tag
      log('REVERSE_PARTIAL_RECEIPT_LOST',@lease_id,@join[:offer],tag)
      return
    end
    if tag==:escape_report && @escape && @escape[:success]
      # Success can be proven by immutable exact parity result metadata even
      # if its one report receipt was lost. Never retry a roll or detach on
      # missing/unmatched proof. Failure has no such result; hold that case.
      @escape[:stage]=:receipt_uncertain
      log('REVERSE_ESCAPE_REPORT_RECEIPT_LOST',@lease_id,@escape[:input])
      return
    end
    if tag==:settle_ack && @victory && @victory[:ack_proof]
      # Hold the map; settlement_tick may replay this ACK once only after
      # a fresh exact committed proof and identical canonical local state.
      @victory[:ack_uncertain]=true
      log('REVERSE_VICTORY_ACK_RECEIPT_LOST',@lease_id,@join[:offer],@victory[:ack_attempts])
      return
    end
    join_fatal('control receipt uncertain '+tag.to_s)
  end

  def self.release_join(reason)
    j=@join
    return unless j
    return join_fatal('cannot release permitted join') if j[:permit] || j[:inserted]
    @ignored_offer=j[:offer]
    @join=nil
    log('REVERSE_JOIN_DENIED_RESUMED',@lease_id,j[:offer],reason)
    false
  end

  def self.rollback_clone(j)
    return unless j && j[:registered]
    c=j[:candidate];id=c[:id]
    ids=$game_party.instance_variable_get(:@actors)
    ids.delete(id) if ids.is_a?(Array)
    registry=$game_actors.instance_variable_get(:@data)
    if registry.is_a?(Array) && registry[id].equal?(c[:actor])
      registry[id]=nil
      registry.pop while registry.length>j[:registry_len] && registry[-1].nil?
    end
    if $data_actors[id].equal?(c[:data])
      $data_actors[id]=nil
      $data_actors.pop while $data_actors.length>j[:data_len] && $data_actors[-1].nil?
    end
    j[:inserted]=false;j[:registered]=false
    log('REVERSE_JOIN_CLONE_ROLLED_BACK_HELD',@lease_id,j[:offer],id)
  rescue StandardError=>e
    log('REVERSE_JOIN_ROLLBACK_ERROR',e.class)
  end

  def self.join_fatal(reason)
    j=@join
    return false unless j
    rollback_clone(j) if j[:registered] && ![:confirmed,:settling,:fatal].include?(j[:stage])
    j[:stage]=:fatal
    @disabled=true;@queue.clear;@pending=nil
    log('REVERSE_JOIN_HELD_NO_ACTIONS',@lease_id,j[:offer],reason)
    false
  end

  def self.insert_clone(scene,j)
    c=j[:candidate];id=c[:id]
    raise 'native state changed before join' unless safe_boundary?(scene) && same_native?(j)
    ids=$game_party.instance_variable_get(:@actors);registry=$game_actors.instance_variable_get(:@data)
    raise 'live roster/registry changed' unless ids==[@owner] && registry.is_a?(Array) &&
      $data_actors.length==id && !$data_actors[id] && !registry[id]
    j[:registry_len]=registry.length;j[:data_len]=$data_actors.length
    j[:registered]=true
    $data_actors[id]=c[:data];registry[id]=c[:actor];ids<<id
    # Verify again in the actual battle context BEFORE native join start
    # effects. No action will execute before server confirms joined.
    raise 'live native clone fidelity differs' unless capture_profile(c[:actor],c[:profile][:character][:template])==c[:profile]
    raise 'native roster not exactly owner and clone' unless $game_party.battle_members.map{|a|a.id}==[@owner,id]
    a=c[:actor]
    # The original late-join semantics initialize only the new battler.
    a.on_battle_start
    a.clear_actions if a.respond_to?(:clear_actions)
    a.make_start_ap(0) if a.respond_to?(:make_start_ap)
    raise 'original troop/owner/guest bag changed during clone start' unless same_native?(j)
    raise 'new clone native start invalid' unless a.alive?
    [:@status_window,:@actor_window].each do |iv|
      w=scene.instance_variable_get(iv);w.refresh if w && w.respond_to?(:refresh)
    end
    j[:inserted]=true
    j[:stage]=:stats
    raise 'native join stats capture failed' unless capture_stats(:join_stats)
    log('REVERSE_NATIVE_CLONE_ADDED',@lease_id,j[:offer],id,$game_troop.object_id,
      $game_troop.members.map{|e|[e.object_id,e.hp,e.respond_to?(:ap) ? e.ap : 0].join(':')}.join(','))
    true
  rescue StandardError=>e
    join_fatal('clone insert '+e.class.to_s+' '+e.message.to_s[0,120])
  end

  def self.join_tick(scene)
    j=@join
    return unless j && !join_frozen?
    if @disabled
      return (j[:ready_sent] || j[:permit]) ? join_fatal('observation failure after ready') : release_join('observation unavailable')
    end
    if !same_native?(j)
      return (j[:ready_sent] || j[:permit]) ? join_fatal('original native state changed while held') : release_join('unsafe native state')
    end
    s=read_status
    if !s || s[:paused]
      if Time.now-j[:at]>JOIN_WAIT
        return (j[:ready_sent] || j[:permit]) ? join_fatal('status lost after ready') : release_join('status unavailable')
      end
      return
    end
    if s[:lease]!=@lease_id || s[:offer]!=j[:offer]
      return (j[:ready_sent] || j[:permit]) ? join_fatal('lease changed after ready') : release_join('offer ended')
    end
    return join_fatal('server held/settlement state') if ['held','settlement_required','ended'].include?(s[:phase]) && (j[:ready_sent] || j[:permit])
    if Time.now-j[:at]>JOIN_WAIT
      return (j[:ready_sent] || j[:permit]) ? join_fatal('join handshake deadline') : release_join('prepare deadline')
    end
    pump
    return if @pending || !@queue.empty? || join_frozen?
    # Wait for bridge's fresh read-your-write sequence.
    return unless s[:seq]==@acked_seq
    case j[:stage]
    when :drain
      return unless s[:phase]=='escrowed' && s[:host]==0 && s[:bag_ready]
      begin
        profile=read_escrow_profile(j[:offer]);bag=read_escrow_bag(j[:offer])
        return unless profile && bag
        raise 'safe boundary lost' unless safe_boundary?(scene)
        j[:candidate]=prepare_clone(profile,bag,j)
        c=j[:candidate]
        # Capture was exact in temporary native context; send that exact
        # typed profile as accepted readiness proof, not an opaque object.
        j[:ready_sent]=true;j[:stage]=:ready_pending
        send_control(:ready_accept,['reverse_ready',@lease_id,j[:offer],@acked_seq,1,c[:id],1]+
          BS2CoopGuestCharacter::FIELDS.map{|k|c[:profile][:character][k]},profile_rows(c[:profile]))
      rescue StandardError=>e
        log('REVERSE_CLONE_FIDELITY_DENIED',@lease_id,j[:offer],e.class,e.message.to_s[0,120])
        j[:stage]=:deny_pending
        send_control(:ready_deny,['reverse_ready',@lease_id,j[:offer],@acked_seq,0,0,0])
      end
    when :await_permit
      c=j[:candidate]
      return unless s[:phase]=='permitted' && s[:host]==c[:id]
      j[:permit]=true
      insert_clone(scene,j)
    when :stats
      c=j[:candidate]
      return unless s[:phase]=='permitted' && s[:host]==c[:id] && j[:inserted]
      j[:stage]=:apply_pending
      send_control(:join_apply,['reverse_join_applied',@lease_id,j[:offer],@acked_seq,c[:id],1])
    when :await_joined
      c=j[:candidate]
      return unless s[:phase]=='joined' && s[:host]==c[:id] && j[:inserted]
      raise 'original native troop changed at joined' unless same_native?(j)
      j[:stage]=:confirmed
      capture_host_escape_chance if parity_escape_enabled?
      capture_owner_escape_chance if owner_escape_enabled?
      log('REVERSE_NATIVE_JOIN_CONFIRMED_NO_ACTIONS',@lease_id,j[:offer],c[:id],@acked_seq,
        $game_troop.object_id,$game_troop.members.map{|e|[e.object_id,e.hp,e.respond_to?(:ap) ? e.ap : 0].join(':')}.join(','))
    end
  rescue StandardError=>e
    j=@join
    if j && (j[:ready_sent] || j[:permit])
      join_fatal('join tick '+e.class.to_s+' '+e.message.to_s[0,120])
    else
      release_join('join tick failed')
    end
  end
end

# Identical local-template equip-slot technique already verified for the
# host's guest clone. Guest real actor is never tagged; only the private
# runtime host clone needs original template-specific slot definitions.
module BS2CoopReverseOwner
  def self.bind_clone_slots(actor,template)
    return false unless actor && $data_actors[template]
    actor.instance_variable_set(:@bs2_reverse_template_actor_id,template)
    slots=actor.equip_slots;items=actor.instance_variable_get(:@equips)
    return false unless items.is_a?(Array) && slots.length<=16 && items.length<=slots.length
    items << Game_BaseItem.new while items.length<slots.length
    true
  end
end
if defined?(Game_Actor) && Game_Actor.method_defined?(:equip_slots)
  class Game_Actor
    alias_method :bs2_reverse_native_slots,:equip_slots
    def equip_slots(*args,&block)
      return bs2_reverse_native_slots(*args,&block) unless @bs2_reverse_template_actor_id
      original_id=@actor_id
      begin
        @actor_id=@bs2_reverse_template_actor_id
        bs2_reverse_native_slots(*args,&block)
      ensure
        @actor_id=original_id
      end
    end
  end
end
# Private second slice: actual native clone attack/guard and atomic victory.
# Holding-only probe remains the default even when clone join is enabled.
module BS2CoopReverseOwner
  def self.action_enabled?
    ENV['BS2_REVERSE_JOIN_PRIVATE']=='1' && ENV['BS2_REVERSE_ACTION_PRIVATE']=='1'
  end
  def self.action_live?
    action_enabled? && @join && @join[:stage]==:confirmed && active?
  end
  # Before any joined native scene advancement verify the exact live lane.
  # Transient stale/offline status freezes (never retries an uncertain action);
  # authoritative held/mismatched identity freezes permanently for recovery.
  def self.joined_network_blocked?
    return false unless action_enabled? && @join && @join[:stage]==:confirmed
    return true if @disabled
    return false if owner_departed? # outer owner frame verifies exact lane
    return false if escape_protocol_active? # remote tick remains frozen; accepted escape can report after disconnect
    s=read_status
    if s && (s[:lease]!=@lease_id || s[:offer]!=@join[:offer] ||
      s[:host]!=@join[:candidate][:id] || s[:owner]!=@owner || s[:map]!=@map ||
      s[:event]!=@event || s[:troop]!=@troop || @origin!=[s[:map],s[:x],s[:y]] || s[:phase]!='joined')
      join_fatal('joined lane changed or held')
      return true
    end
    blocked=!s || s[:paused]
    if blocked && !@joined_paused
      log('REVERSE_JOIN_NETWORK_FROZEN',@lease_id,@join[:offer],s ? s[:phase] : 'stale')
    elsif !blocked && @joined_paused
      log('REVERSE_JOIN_NETWORK_RESUMED',@lease_id,@join[:offer])
    end
    @joined_paused=blocked
    blocked
  rescue StandardError=>e
    join_fatal('joined status '+e.class.to_s)
    true
  end
  def self.remote_holding?
    action_enabled? && @join && @join[:stage]==:confirmed && (!!@remote_input || !!@remote_item_pending || @disabled)
  end
  QUICK_ITEM_IVAR=:@hzm_vxa_quickSkill_can_use_item
  def self.private_item1_enabled?
    ENV['BS2_REVERSE_ITEM1_PRIVATE']=='1'
  end
  def self.private_item_actor?(a)
    private_item1_enabled? && @join && @join[:candidate] && a.equal?(@join[:candidate][:actor])
  end
  # Host bag swapping assumes the real guest owner is present. During
  # departure the sole clone owns the actual party bag, not a swapped bag.
  def self.item_joined_lane?
    action_live? && @join && @join[:inserted] && !owner_departed? && !@owner_transition &&
      $game_party.battle_members.map{|a|a.id}==[@owner,@join[:candidate][:id]]
  end
  def self.native_item1_definition?(item)
    return false unless item.equal?($data_items[1]) && item.is_a?(RPG::Item) && item.id==1 &&
      item.scope==7 && item.occasion==0 && item.consumable==true && item.itype_id==1 && item.repeats==1 &&
      item.hit_type==0 && item.success_rate==100 && item.tp_gain==0 && item.speed==0 && item.damage.type==0 &&
      item.effects.map{|e|[e.code,e.data_id,e.value1,e.value2]}==[[11,1,0.5,0.0],[22,61,1.0,0.0]] &&
      defined?(HZM_VXA::QuickSkill::ITEM_COUNT_PARTY) && HZM_VXA::QuickSkill::ITEM_COUNT_PARTY==true
    tag=item.hzm_vxa_note_match(HZM_VXA::QuickSkill::QUICK_KEYS)
    tag.is_a?(Array) && tag[0].to_i==99
  rescue StandardError
    false
  end
  def self.host_quick_items
    @join[:candidate][:quick_items]||=[]
  end
  def self.host_item_context(a,consume=false)
    raise 'host item context outside exact native clone' unless private_item_actor?(a) && item_joined_lane?
    if @host_item_depth>0
      raise 'nested native host item consumption' if consume
      return yield
    end
    party=$game_party;c=@join[:candidate]
    before=BS2CoopGuestInventory.copy_bag(c[:bag]);quick_before=host_quick_items.dup
    fields=BS2CoopGuestInventory::FIELDS
    original=fields.inject({}){|h,(kind,ivar)|h[kind]=party.instance_variable_get(ivar);h}
    quick_defined=party.instance_variable_defined?(QUICK_ITEM_IVAR)
    original_quick=party.instance_variable_get(QUICK_ITEM_IVAR)
    @host_item_depth+=1
    begin
      BS2CoopGuestInventory.apply_party(before)
      party.instance_variable_set(QUICK_ITEM_IVAR,quick_before.dup)
      result=yield
      raise 'native party identity changed during host item context' unless $game_party.equal?(party)
      after=BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)
      quick_after=party.instance_variable_get(QUICK_ITEM_IVAR)
      raise 'native host escrow bag/counter invalid' unless BS2CoopGuestInventory.valid?(after) && quick_after.is_a?(Array)
      if consume
        expected=BS2CoopGuestInventory.copy_bag(before);qty=expected[:item].fetch(1,0)
        raise 'native host item quantity underflow' unless qty>0
        if qty==1;expected[:item].delete(1);else;expected[:item][1]=qty-1;end
        raise 'native host item consumption not exactly one' unless after==expected && quick_after==quick_before+[1]
        c[:bag]=after;c[:quick_items]=quick_after.dup
      else
        raise 'native item eligibility/menu changed host bag or counter' unless after==BS2CoopGuestInventory.canonical(before) && quick_after==quick_before
      end
      result
    ensure
      fields.each{|kind,ivar|party.instance_variable_set(ivar,original[kind])}
      if quick_defined
        party.instance_variable_set(QUICK_ITEM_IVAR,original_quick)
      elsif party.instance_variable_defined?(QUICK_ITEM_IVAR)
        party.remove_instance_variable(QUICK_ITEM_IVAR)
      end
      @host_item_depth-=1
    end
  end
  def self.reset_host_quick_count(party)
    return unless private_item1_enabled? && item_joined_lane? && party.equal?($game_party)
    raise 'unexpected native quick reset inside host item context' if @host_item_depth>0
    host_quick_items.clear
  end
  def self.remote_item1_targets(a)
    return [] unless private_item_actor?(a) && item_joined_lane? && a.alive? && a.hp<a.mhp &&
      @join[:candidate][:bag][:item].fetch(1,0)>0 && native_item1_definition?($data_items[1]) && a.usable?($data_items[1])
    $game_party.battle_members.select{|v|v.equal?(a) && v.alive?}.map{|v|v.index}.select{|i|i.is_a?(Integer) && (0..63).include?(i)}
  rescue StandardError
    []
  end
  def self.native_host_item_use(a,item)
    tx=@remote_item_pending
    raise 'native host item use lacks accepted exact transaction' unless tx && tx[:stage]==:native && !tx[:used] &&
      a.equal?(tx[:actor]) && native_item1_definition?(item) && a.current_action && a.current_action.item.equal?(item) &&
      a.current_action.target_index==tx[:target] && remote_item1_targets(a).include?(tx[:target]) &&
      @join[:candidate][:bag][:item].fetch(1,0)==tx[:old_qty]
    result=host_item_context(a,true){yield}
    tx[:used]=true
    tx[:new_qty]=@join[:candidate][:bag][:item].fetch(1,0)
    tx[:quick_after]=host_quick_items.count(1)
    raise 'native quick count changed incorrectly' unless tx[:new_qty]==tx[:old_qty]-1 && tx[:quick_after]==tx[:quick_before]+1
    result
  rescue StandardError=>e
    join_fatal('native host item use '+e.class.to_s+' '+e.message.to_s[0,100])
    raise
  end
  def self.native_item1_ap(a)
    row(a,true).split(',')[-1].to_i
  end
  # Drive the actual game callbacks: original item menu -> original ally
  # selection -> QuickSkill next_command. Never synthesize HP or consumption.
  def self.commit_native_item1(scene,r)
    a=r[:actor];target=r[:choice][1];item=$data_items[1]
    raise 'another host item proof pending' if @remote_item_pending
    qty=@join[:candidate][:bag][:item].fetch(1,0)
    raise 'native item1 stale before callback' unless r[:item_qty]==qty && remote_item1_targets(a).include?(target)
    party=$game_party;guest_bag=BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)
    guest_quick=party.instance_variable_get(QUICK_ITEM_IVAR)
    guest_quick_snapshot=guest_quick.is_a?(Array) ? guest_quick.dup : guest_quick
    guest_last=party.last_item.object;guest=$game_party.leader;guest_hp=guest.hp;guest_mp=guest.mp
    window=scene.instance_variable_get(:@item_window);ally=scene.instance_variable_get(:@actor_window)
    raise 'native item or ally menu missing' unless window && ally && party.last_item
    tx={:id=>r[:id],:actor=>a,:target=>target,:old_qty=>qty,:hp_before=>a.hp,:ap_before=>native_item1_ap(a),
      :quick_before=>host_quick_items.count(1),:stage=>:native,:at=>Time.now}
    @remote_item_pending=tx
    begin
      host_item_context(a) do
        window.refresh
        data=window.instance_variable_get(:@data);index=data && data.index{|v|v.equal?(item)}
        raise 'original host escrow item menu missing item1' unless index
        window.select(index)
        raise 'original native item menu wrong selection' unless window.item.equal?(item)
        window.deactivate
        scene.send(:on_item_ok)
        raise 'original QuickSkill callback did not select item/ally' unless r[:action].item.equal?(item) &&
          scene.instance_variable_get(:@hzm_vxa_quickSkill_skill).equal?(item) && ally.active
      end
    ensure
      party.last_item.object=guest_last
      window.refresh;window.hide;window.deactivate
    end
    raise 'guest bag/counter changed in native item menu' unless BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==guest_bag &&
      party.instance_variable_get(QUICK_ITEM_IVAR).equal?(guest_quick)
    ally.select(target)
    raise 'native ally menu selected wrong target' unless ally.index==target
    ally.deactivate
    # QuickSkill may synchronously reopen the same actor command. Make the
    # next native input epoch possible, but keep wire publication gated.
    @remote_input=nil
    scene.send(:on_actor_ok)
    tx[:hp_after]=a.hp;tx[:ap_after]=native_item1_ap(a)
    raise 'native item1 did not execute exactly once and heal' unless tx[:used] && tx[:action_token] && tx[:hp_after]>tx[:hp_before] && tx[:ap_after]==tx[:ap_before]
    raise 'QuickSkill native marker remained active' if scene.instance_variable_get(:@hzm_vxa_quickSkill_skill) || scene.instance_variable_get(:@hzm_vxa_quickSkill_active)
    raise 'native QuickSkill did not return same actor input epoch' unless BattleManager.actor.equal?(a) && @remote_input &&
      @remote_input[:actor].equal?(a) && @remote_input[:id]==tx[:id]+1
    raise 'guest native state changed during host QuickSkill' unless guest.hp==guest_hp && guest.mp==guest_mp &&
      BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==guest_bag && party.last_item.object.equal?(guest_last) &&
      party.instance_variable_get(QUICK_ITEM_IVAR).equal?(guest_quick) && guest_quick==guest_quick_snapshot
    tx[:stage]=:proof_ready
    log('REVERSE_NATIVE_ITEM1_USED',@lease_id,tx[:id],a.id,target,tx[:old_qty],tx[:new_qty],tx[:hp_before],tx[:hp_after],tx[:ap_before],tx[:ap_after],tx[:quick_before],tx[:quick_after],@remote_input[:id])
    true
  rescue StandardError=>e
    join_fatal('native QuickSkill item1 '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.item_proof_tick
    tx=@remote_item_pending;return unless tx
    return join_fatal('native item proof timeout') if Time.now-tx[:at]>30
    pump
    return if @pending || !@queue.empty? || tx[:stage]!=:proof_ready || !tx[:action_seq]
    status=read_status
    return unless status && !status[:paused] && status[:phase]=='joined' && status[:lease]==@lease_id &&
      status[:offer]==@join[:offer] && status[:seq]==@acked_seq && status[:host]==tx[:actor].id
    tx[:stage]=:proof_pending
    send_control(:item_used,['reverse_item_used',@lease_id,@join[:offer],@acked_seq,tx[:id],tx[:actor].id,1,tx[:target],
      tx[:old_qty],tx[:new_qty],tx[:action_seq],tx[:hp_before],tx[:hp_after],tx[:ap_before],tx[:ap_after],tx[:quick_before],tx[:quick_after],1,1])
  rescue StandardError=>e
    join_fatal('native item proof '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.private_all_skill_enabled?(id)
    [9,15,25,30].include?(id) && ENV['BS2_REVERSE_SKILL'+id.to_s+'_PRIVATE']=='1'
  end
  # Exact original certain-hit #9 scope2 uses all live enemies.
  # The action accepts only the native no-selection token, no caller list.
  def self.remote_zero_cost_enemy_skill_targets(a,id)
    return [] unless id==9 && private_all_skill_enabled?(id) && action_live? &&
      !owner_departed? && !@owner_transition && @join[:candidate] &&
      a.equal?(@join[:candidate][:actor]) && a.alive? && !a.confusion? && ![a.attack_skill_id,a.guard_skill_id].include?(id)
    f=@join[:candidate][:profile][:fidelity];learned=a.instance_variable_get(:@skills)
    return [] unless f[:learned].include?(id) && f[:skills].include?(id) && learned.is_a?(Array) &&
      learned.include?(id) && a.skills.any?{|v|v.id==id}
    item=$data_skills[id]
    return [] unless item.is_a?(RPG::Skill) && item.id==id && item.scope==2 && item.occasion==1 &&
      item.stype_id==1 && item.mp_cost==0 && item.tp_cost==0 && item.hit_type==0 && item.success_rate==100 &&
      item.repeats==1 && item.tp_gain==0 && item.speed==0 && item.required_wtype_id1==0 && item.required_wtype_id2==0 &&
      item.note.empty? && item.effects.empty? && item.damage.type==1 && item.damage.element_id==4 &&
      item.damage.variance==20 && item.damage.critical==false && !item.need_selection? &&
      item.for_opponent? && item.for_all? && !item.for_random?
    formula=item.damage.formula
    # Compare identical original arithmetic formula bytes against a second
    # native DB record. Reference #8 is not authorized by this gate.
    reference_id=8
    reviewed=$data_skills[reference_id]
    return [] unless formula.is_a?(String) && formula.bytesize==21 &&
      formula =~ /\A(?:[0-9.()+*\/\-\s]|[ab]\.(?:atk|def|mat|mdf|agi|luk|mhp|mmp|hp|mp))+\z/ &&
      reviewed.is_a?(RPG::Skill) && reviewed.id==reference_id && formula==reviewed.damage.formula &&
      remote_quick_idle?(SceneManager.scene)
    return [] unless item.item_cost==0 && a.skill_gold_cost(item)==0 && a.skill_hp_cost(item)==0 &&
      a.skill_mp_cost(item)==0 && a.skill_tp_cost(item)==0 && a.usable?(item)
    actors=$game_party.battle_members
    return [] unless actors.length==2 && actors[0].id==@owner && actors[1].equal?(a) && !$game_troop.alive_members.empty?
    [-1]
  rescue StandardError
    []
  end
  # Exact reviewed no-explicit-selection native actions only.
  def self.remote_all_skill_targets(a,id)
    return remote_zero_cost_enemy_skill_targets(a,id) if id==9
    return [] unless private_all_skill_enabled?(id) && action_live? && !owner_departed? && !@owner_transition && @join[:candidate] &&
      a.equal?(@join[:candidate][:actor]) && a.alive? && !a.confusion? && ![a.attack_skill_id,a.guard_skill_id].include?(id)
    f=@join[:candidate][:profile][:fidelity];learned=a.instance_variable_get(:@skills)
    return [] unless f[:learned].include?(id) && f[:skills].include?(id) && learned.is_a?(Array) &&
      learned.include?(id) && a.skills.any?{|v|v.id==id}
    item=$data_skills[id];healing=id==15
    return [] unless item.is_a?(RPG::Skill) && item.id==id && item.scope==(healing ? 8 : 2) &&
      item.occasion==(healing ? 0 : 1) && item.stype_id==1 && item.mp_cost==12 && item.tp_cost==0 &&
      item.hit_type==(healing ? 0 : 2) && item.success_rate==100 && item.repeats==1 && item.tp_gain==0 &&
      item.speed==0 && item.required_wtype_id1==0 && item.required_wtype_id2==0 && item.note.empty? && item.effects.empty? &&
      item.damage.type==(healing ? 3 : 1) && item.damage.element_id==(id==30 ? 10 : 9) && item.damage.variance==20 &&
      item.damage.critical==(!healing) && !item.need_selection?
    formula=item.damage.formula
    return [] unless formula.is_a?(String) && formula.bytesize<=128 &&
      formula =~ /\A(?:[0-9.()+*\/\-\s]|[ab]\.(?:atk|def|mat|mdf|agi|luk|mhp|mmp|hp|mp))+\z/
    if id==30
      reviewed=$data_skills[25]
      return [] unless reviewed.is_a?(RPG::Skill) && formula==reviewed.damage.formula &&
        remote_quick_idle?(SceneManager.scene)
    end
    return [] unless item.item_cost==0 && a.skill_gold_cost(item)==0 && a.skill_hp_cost(item)==0 &&
      a.skill_mp_cost(item)==12 && a.skill_tp_cost(item)==0 && a.mp>=12 && a.usable?(item)
    actors=$game_party.battle_members
    return [] unless actors.length==2 && actors[0].id==@owner && actors[1].equal?(a)
    if healing
      return [] unless item.for_friend? && !item.for_dead_friend? && actors.any?{|v|v.alive? && v.hp<v.mhp}
    else
      return [] unless item.for_opponent? && !$game_troop.alive_members.empty?
    end
    [-1]
  rescue StandardError
    []
  end
  def self.private_single_skill_enabled?(id)
    [14,28].include?(id) && ENV['BS2_REVERSE_SKILL'+id.to_s+'_PRIVATE']=='1'
  end
  def self.private_skill14_enabled?
    private_single_skill_enabled?(14)
  end
  def self.remote_skill14_targets(a)
    remote_single_skill_targets(a,14)
  end
  # Exact original single-enemy IDs only. Native item/gold/HP costs and
  # unreviewed shapes are rejected. Skill28 is the element-10 counterpart
  # of skill14, with identical arithmetic formula and MP6 cost.
  # The original QuickSkill scene retains a normal attack/skill selection
  # marker after a non-quick action. Reject active, tagged or unknown markers,
  # not the verified ordinary native data object itself.
  def self.remote_quick_idle?(scene)
    return false unless scene.is_a?(Scene_Battle)
    return false if scene.instance_variable_get(:@hzm_vxa_quickSkill_active)
    marker=scene.instance_variable_get(:@hzm_vxa_quickSkill_skill)
    return true if marker.nil?
    native=if marker.is_a?(RPG::Skill)
      $data_skills[marker.id]
    elsif marker.is_a?(RPG::Item)
      $data_items[marker.id]
    end
    return false unless native.equal?(marker) && marker.respond_to?(:hzm_vxa_note_match) &&
      defined?(HZM_VXA::QuickSkill::QUICK_KEYS)
    !marker.hzm_vxa_note_match(HZM_VXA::QuickSkill::QUICK_KEYS)
  rescue StandardError
    false
  end
  def self.remote_single_skill_targets(a,id)
    return [] unless private_single_skill_enabled?(id) && action_live? && @join[:candidate] &&
      a.equal?(@join[:candidate][:actor]) && a.alive? && ![a.attack_skill_id,a.guard_skill_id].include?(id)
    if id==28
      return [] if owner_departed? || @owner_transition || a.confusion?
      actors=$game_party.battle_members
      scene=SceneManager.scene
      return [] unless actors.length==2 && actors[0].id==@owner && actors[1].equal?(a) &&
        remote_quick_idle?(scene)
    end
    f=@join[:candidate][:profile][:fidelity];learned=a.instance_variable_get(:@skills)
    return [] unless f[:learned].include?(id) && f[:skills].include?(id) && learned.is_a?(Array) &&
      learned.include?(id) && a.skills.any?{|v|v.id==id}
    item=$data_skills[id]
    return [] unless item.is_a?(RPG::Skill) && item.id==id && item.scope==1 && item.occasion==1 &&
      item.stype_id==1 && item.mp_cost==6 && item.tp_cost==0 && item.hit_type==2 && item.success_rate==100 &&
      item.repeats==1 && item.tp_gain==0 && item.speed==0 && item.required_wtype_id1==0 && item.required_wtype_id2==0 &&
      item.note.empty? && item.effects.empty? && item.damage.type==1 && item.damage.element_id==(id==14 ? 9 : 10) &&
      item.damage.variance==20 && item.damage.critical==true
    formula=item.damage.formula
    return [] unless formula.is_a?(String) && formula.bytesize<=128 &&
      formula =~ /\A(?:[0-9.()+*\/\-\s]|[ab]\.(?:atk|def|mat|mdf|agi|luk|mhp|mmp|hp|mp))+\z/
    if id==28
      reviewed=$data_skills[14]
      return [] unless reviewed.is_a?(RPG::Skill) && formula==reviewed.damage.formula &&
        item.for_opponent? && item.need_selection?
    end
    return [] unless item.item_cost==0 && a.skill_gold_cost(item)==0 && a.skill_hp_cost(item)==0 &&
      a.skill_mp_cost(item)==6 && a.skill_tp_cost(item)==0 && a.mp>=6 && a.usable?(item)
    $game_troop.alive_members.map{|e|e.index}.select{|i|i.is_a?(Integer) && (0..63).include?(i)}.uniq.sort.first(8)
  rescue StandardError
    []
  end
  def self.remote_actor_selected(scene)
    return unless action_live?
    a=BattleManager.actor;c=@join[:candidate]
    return unless a && a.id==c[:id]
    if spectator_enabled? && a.dead?
      release_dead_reverse_input(scene)
      return
    end
    raise 'duplicate remote actor input' if @remote_input
    raise 'remote actor identity or native input missing' unless a.equal?(c[:actor]) && a.alive? && a.input
    targets=$game_troop.alive_members.map{|e|e.index}.uniq.sort
    options={}
    attack=a.attack_skill_id;guard=a.guard_skill_id
    options[attack]=targets if $data_skills[attack] && a.usable?($data_skills[attack]) && !targets.empty?
    options[guard]=[-1] if guard!=attack && $data_skills[guard] && a.usable?($data_skills[guard])
    raise_targets=remote_raise_targets(a)
    options[33]=raise_targets unless raise_targets.empty?
    raise34_targets=remote_raise34_targets(a)
    options[34]=raise34_targets unless raise34_targets.empty?
    [14,28].each do |id|
      single_targets=remote_single_skill_targets(a,id)
      options[id]=single_targets unless single_targets.empty?
    end
    [9,15,25,30].each do |id|
      all_targets=remote_all_skill_targets(a,id)
      options[id]=all_targets unless all_targets.empty?
    end
    item_targets=remote_item1_targets(a)
    item_qty=item_targets.empty? ? 0 : @join[:candidate][:bag][:item].fetch(1,0)
    escape_ok=parity_escape_enabled? && escape_available_for?(a)
    raise 'no permitted native attack/guard/skill/item/escape' if options.empty? && item_targets.empty? && !escape_ok
    @input_id+=1
    @remote_input={:id=>@input_id,:stage=>:drain,:actor=>a,:action=>a.input,:scene=>scene,
      :options=>options,:attack=>attack,:guard=>guard,:escape=>escape_ok,:old_item=>a.input.item,:item_targets=>item_targets,:item_qty=>item_qty,:at=>Time.now}
    w=scene.instance_variable_get(:@actor_command_window)
    w.deactivate if w && w.respond_to?(:deactivate)
    w.close if w && w.respond_to?(:close)
    capture_stats(:remote_input_stats)
    log('REVERSE_NATIVE_REMOTE_INPUT',@lease_id,@join[:offer],@input_id,c[:id])
  rescue StandardError=>e
    join_fatal('remote input capture '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.remote_choice(r)
    data=read_escrow_file('reverse-input.tsv','BS2REVINPUT1',@join[:offer],4096)
    return nil unless data
    h,rows=data
    return nil unless h.length==10 && h[5]==@acked_seq.to_s && h[6]==r[:id].to_s &&
      h[7]==r[:actor].id.to_s && h[8]=='selected' && h[9]=='0'
    selected=rows.select{|line|line.start_with?("S\t")}
    raise 'ambiguous remote choice' unless selected.length==1
    a=selected[0].split("\t",-1)
    if a==['S','escape','0','-1']
      raise 'escape not offered' unless r[:escape] && parity_escape_enabled?
      return [:escape,-1]
    end
    if a.length==4 && a[1]=='item'
      raise 'invalid or unoffered host item' unless private_item1_enabled? && a[2]=='1' && a[3] =~ /\A[0-9]{1,2}\z/ &&
        r[:item_qty]>0 && r[:item_targets].include?(a[3].to_i)
      return [:item,a[3].to_i]
    end
    raise 'invalid choice' unless a.length==4 && a[1]=='skill'
    skill=join_number(a[2],1,999999)
    raise 'invalid target token' unless a[3] =~ /\A(?:-1|[0-9]{1,2})\z/
    target=a[3].to_i
    raise 'choice not offered' unless r[:options][skill] && r[:options][skill].include?(target)
    [skill,target]
  end
  def self.validate_remote(r)
    a=r[:actor];skill,target=r[:choice]
    raise 'remote native input changed' unless BattleManager.actor.equal?(a) && a.alive? && a.input.equal?(r[:action]) && $game_party.battle_members.include?(a)
    if skill==:item
      raise 'remote item target/cost/quantity or native input stale' unless r[:action].item.equal?(r[:old_item]) &&
        r[:item_targets].include?(target) && r[:item_qty]==@join[:candidate][:bag][:item].fetch(1,0) && remote_item1_targets(a).include?(target)
      return true
    end
    if skill==:escape
      raise 'remote native escape no longer available' unless target==-1 && r[:escape] && escape_available_for?(a)
      return true
    end
    if private_all_skill_enabled?(skill) && skill!=r[:attack] && skill!=r[:guard]
      raise 'remote all-target skill stale or unusable' unless target==-1 && r[:action].item.equal?(r[:old_item]) &&
        r[:options][skill]==[-1] && remote_all_skill_targets(a,skill)==[-1]
      return true
    end
    if private_single_skill_enabled?(skill) && skill!=r[:attack] && skill!=r[:guard]
      raise 'remote single-target skill or native input stale' unless r[:action].item.equal?(r[:old_item]) &&
        r[:options][skill] && r[:options][skill].include?(target) && remote_single_skill_targets(a,skill).include?(target)
      return true
    end
    if skill==34 && private_raise34_enabled? && skill!=r[:attack] && skill!=r[:guard]
      raise 'remote all-dead-ally Raise34 stale or unusable' unless target==-1 && r[:action].item.equal?(r[:old_item]) &&
        r[:options][34]==[-1] && remote_raise34_targets(a)==[-1]
      return true
    end
    if skill==33 && parity_raise_enabled?
      raise 'remote Raise target stale/unusable' unless r[:options][33] && r[:options][33].include?(target) && remote_raise_targets(a).include?(target)
      return true
    end
    raise 'remote native skill changed' unless [a.attack_skill_id,a.guard_skill_id].include?(skill) && $data_skills[skill] && a.usable?($data_skills[skill])
    if skill==r[:attack]
      raise 'remote enemy target stale' unless $game_troop.alive_members.any?{|e|e.index==target}
    else
      raise 'remote guard target invalid' unless skill==r[:guard] && target==-1
    end
    true
  end
  def self.remote_tick(scene)
    return if @disabled
    return item_proof_tick if @remote_item_pending
    return unless @remote_input
    r=@remote_input;s=read_status
    if escape_protocol_active?
      return host_only_escape_protocol_tick(scene,r,s) if owner_departed?
      return escape_protocol_tick(scene,r,s)
    end
    expected_phase=owner_departed? ? 'owner_departed' : 'joined'
    if !s || s[:paused] || s[:phase]!=expected_phase || s[:lease]!=@lease_id || s[:offer]!=@join[:offer] || s[:host]!=r[:actor].id
      return join_fatal('remote lane unavailable') if Time.now-r[:at]>30
      return
    end
    pump
    return if @pending || !@queue.empty? || s[:seq]!=@acked_seq
    case r[:stage]
    when :drain
      options=r[:options].keys.sort.map{|id|['skill',id,r[:options][id].join(',')].join(':')}
      options<<['item',1,r[:item_targets].join(','),r[:item_qty]].join(':') unless r[:item_targets].empty?
      options<<'escape:0:-1' if r[:escape]
      opts=options.join(';')
      r[:stage]=:open_pending
      send_control(:input_open,['reverse_input_open',@lease_id,@join[:offer],@acked_seq,r[:id],r[:actor].id,opts])
    when :waiting
      choice=remote_choice(r);return unless choice
      r[:choice]=choice;validate_remote(r)
      r[:stage]=:finish_pending
      send_control(:input_finish,['reverse_input_finish',@lease_id,@join[:offer],@acked_seq,r[:id],'true'])
    when :accepted
      validate_remote(r)
      skill,target=r[:choice];a=r[:action]
      return commit_native_item1(scene,r) if skill==:item
      if skill==r[:attack]
        a.set_attack;a.target_index=target
      elsif private_all_skill_enabled?(skill) && skill!=r[:guard]
        a.set_skill(skill);a.target_index=-1
        actor=r[:actor];actor.last_skill.object=$data_skills[skill] if actor.respond_to?(:last_skill) && actor.last_skill
        log('REVERSE_NATIVE_REMOTE_ALL_SKILL_SELECTED',@lease_id,r[:id],actor.id,skill,-1)
      elsif private_single_skill_enabled?(skill) && skill!=r[:guard]
        a.set_skill(skill);a.target_index=target
        actor=r[:actor];actor.last_skill.object=$data_skills[skill] if actor.respond_to?(:last_skill) && actor.last_skill
        log('REVERSE_NATIVE_REMOTE_SKILL'+skill.to_s+'_SELECTED',@lease_id,r[:id],actor.id,skill,target)
      elsif skill==34 && private_raise34_enabled? && skill!=r[:guard]
        a.set_skill(34);a.target_index=-1
        actor=r[:actor];actor.last_skill.object=$data_skills[34] if actor.respond_to?(:last_skill) && actor.last_skill
        log('REVERSE_NATIVE_REMOTE_RAISE34_SELECTED',@lease_id,r[:id],actor.id,34,-1)
      elsif skill==33 && parity_raise_enabled?
        a.set_skill(33);a.target_index=target
        actor=r[:actor];actor.last_skill.object=$data_skills[33] if actor.respond_to?(:last_skill) && actor.last_skill
        log('REVERSE_NATIVE_REMOTE_RAISE_SELECTED',@lease_id,r[:id],actor.id,33,target)
      else
        a.set_guard;a.target_index=-1
      end
      @remote_input=nil
      log('REVERSE_NATIVE_REMOTE_SELECTED',@lease_id,r[:id],r[:actor].id,skill,target)
      scene.send(:next_command)
    end
  rescue StandardError=>e
    join_fatal('remote input '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.action_control_receipt(tag,status)
    if tag==:item_used && @remote_item_pending && @remote_item_pending[:stage]==:proof_pending
      log('REVERSE_NATIVE_ITEM1_PROOF_ACK',@lease_id,@remote_item_pending[:id],@remote_item_pending[:new_qty])
      @remote_item_pending=nil
    elsif tag==:host_only_escape_report && @owner_departure && @owner_departure[:terminal_escape]
      t=@owner_departure[:terminal_escape]
      raise 'unexpected host-only escape receipt' unless t[:stage]==:report_pending && @acked_seq==t[:seq]
      @acked_seq+=1;t[:stage]=:report_acked
    elsif tag==:input_open && @remote_input && @remote_input[:stage]==:open_pending
      @remote_input[:stage]=:waiting
    elsif tag==:input_finish && @remote_input && @remote_input[:stage]==:finish_pending
      @remote_input[:stage]=:accepted
    elsif tag==:escape_report && @escape && @escape[:stage]==:report_pending
      @acked_seq+=(@escape[:success] ? 2 : 1)
      @escape[:stage]=:report_acked
    elsif [:owner_escape_intent,:owner_escape_report,:owner_rejoin_prepare,:owner_rejoin_applied].include?(tag) && @owner_transition
      owner_transition_receipt(tag)
    elsif [:host_only_finish,:host_only_owner_confirm].include?(tag) && @owner_departure
      @owner_departure[tag]=true
    elsif [:partial_reward_host,:partial_reward_guest,:partial_death_finish].include?(tag) && @partial
      @partial[tag]=true
    elsif [:settle_host,:settle_guest,:settle_ack].include?(tag) && @victory
      @victory[tag]=true
    else
      join_fatal('unexpected action receipt '+tag.to_s)
    end
  end
  def self.record_victory_gold(n)
    @reward_gold+=n if action_live? && @recording_gold && n.is_a?(Integer) && n>0
  end
  def self.reward_gold
    return host_only_reward(:gold){yield} if owner_departed?
    return yield unless action_live?
    raise 'duplicate native gold award' if @gold_done
    @recording_gold=true
    begin
      result=yield
      @gold_done=true
      result
    ensure
      @recording_gold=false
    end
  end
  def self.reward_drops
    return host_only_reward(:drops){yield} if owner_departed?
    return yield unless action_live?
    raise 'duplicate native drop award' if @reward_roll
    result=yield
    original=BS2CoopGuestInventory.party_bag
    host=BS2CoopGuestInventory.copy_bag(@join[:candidate][:bag])
    drops=$game_troop.make_drop_items.select{|item|item.is_a?(RPG::Item)||item.is_a?(RPG::Weapon)||item.is_a?(RPG::Armor)}
    begin
      BS2CoopGuestInventory.apply_party(host)
      $game_party.gain_gold(@reward_gold)
      drops.each{|item|$game_party.gain_item(item,1)}
      @host_final_bag=BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)
    ensure
      BS2CoopGuestInventory.apply_party(original)
    end
    @reward_roll=true
    log('REVERSE_NATIVE_SPLIT_REWARD',@lease_id,@reward_gold,drops.map{|item|item.id}.join(','))
    result
  end
  def self.prepare_victory(result)
    j=@join
    return join_fatal('unsupported non-victory result') unless result==0 && !@remote_input && @gold_done && @reward_roll && @host_final_bag
    a=j[:candidate][:actor];owner=$game_actors[@owner]
    raise 'native victory actor identity invalid' unless a.alive? && owner.alive? && $game_party.all_members.include?(a) && $game_party.leader.equal?(owner)
    @victory={:result=>0,:host=>{:character=>BS2CoopGuestCharacter.capture(a,j[:candidate][:profile][:character][:template]),:bag=>@host_final_bag},
      :guest=>{:character=>BS2CoopGuestCharacter.capture(owner,@owner),:bag=>BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)}}
    rollback_clone(j)
    raise 'clone not removed from native party' unless $game_party.all_members.map{|v|v.id}==[@owner]
    j[:stage]=:settling
    log('REVERSE_NATIVE_VICTORY_CAPTURED',@lease_id,j[:offer],@victory[:host][:bag][:gold],@victory[:guest][:bag][:gold])
  rescue StandardError=>e
    join_fatal('native victory capture '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.settlement_rows(part)
    rows=part[:character][:equips].map{|slot,kind,id|['C',slot,BS2CoopGuestCharacter::CODES.keys.find{|k|BS2CoopGuestCharacter::CODES[k]==kind},id]}
    {:item=>'I',:weapon=>'W',:armor=>'A'}.each{|k,code|part[:bag][k].keys.sort.each{|i|rows<<['B',code,i,part[:bag][k][i]]}}
    rows
  end
  def self.settlement_tick
    return unless @victory && @join && @join[:stage]==:settling && !@disabled
    pump
    return unless @end_acked && !@pending && @queue.empty?
    data=read_escrow_file('reverse-settlement.tsv','BS2REVSET1',@join[:offer],512)
    return unless data
    h,rows=data
    return unless rows.empty? && h.length==13 && h[5]==@acked_seq.to_s && h[7,4].all?{|v|['0','1'].include?(v)}
    bag_rev=join_number(h[11],0,MAX_SEQ);char_rev=join_number(h[12],0,MAX_SEQ)
    case h[6]
    when 'settlement_required'
      death=@victory[:result]==2
      if death
        status=read_status
        return unless status && !status[:paused] && status[:phase]=='settlement_required' && status[:lease]==@lease_id && status[:offer]==@join[:offer] && status[:seq]==@acked_seq
      end
      # During native defeat, each actual participant owns its own recovery
      # result. The guest cannot stage the host's character or bag.
      tag=death ? (h[8]=='0' ? :settle_guest : nil) : (h[7]=='0' ? :settle_host : (h[8]=='0' ? :settle_guest : nil))
      return unless tag
      return if @victory[tag]  # wait for fresh state after matching receipt
      part=@victory[tag==:settle_host ? :host : :guest]
      fields=['reverse_'+tag.to_s,@lease_id,@join[:offer],@acked_seq,death ? 2 : 0,bag_rev,char_rev]+
        BS2CoopGuestCharacter::FIELDS.map{|k|part[:character][k]}+[part[:bag][:gold]]
      fields+=[1,11] if death
      @death[:guest_part_sent]=true if death
      send_control(tag,fields,settlement_rows(part))
    when 'committed'
      return if h[10]=='1' || @victory[:settle_ack]
      expected=@victory[:guest]
      b=BS2CoopGuestInventory.read_state;c=BS2CoopGuestCharacter.read_state
      return unless b && c && b[:revision]==bag_rev && c[:revision]==char_rev && b[:bag]==expected[:bag] && c[:character]==expected[:character]
      actor=$game_party.leader
      raise 'guest local victory changed before ack' unless BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==expected[:bag] && BS2CoopGuestCharacter.capture(actor,@owner)==expected[:character]
      # Committed status plus exact typed local character/bag is the atomic
      # server proof for this reviewed encounter. Apply its one D flag before
      # acknowledging; no other story switch or local reward is changed.
      if @victory[:host_only] && @victory[:result]!=0
        raise 'local departed owner moved or encounter flag changed' unless host_only_local_nonvictory_equal?
        @victory[:flag_applied]=true
      elsif @victory[:result]==2
        raise 'local death location or encounter flag changed' unless death_local_result_equal? && !$game_self_switches[[@map,@event,'D']]
        unless @victory[:flag_applied]
          @victory[:flag_applied]=true
          log('REVERSE_GUEST_LOCAL_DEATH_FLAG',@lease_id,@map,@event,0)
        end
      else
        if @victory[:partial] && @partial[:dead_slot]==2
          raise 'partial native guest recovery location changed' unless partial_recovery_equal?(nil)
        else
          raise 'guest victory encounter map changed' unless $game_map.map_id==@map && reviewed_encounter?(@map,@event,@troop)
        end
      key=[@map,@event,'D']
      unless @victory[:flag_applied]
        $game_self_switches[key]=true
        $game_map.need_refresh=true
        event=$game_map.events[@event] if $game_map.map_id==@map;event.refresh if event
        raise 'local victory flag failed' unless $game_self_switches[key]
        @victory[:flag_applied]=true
        log('REVERSE_GUEST_LOCAL_VICTORY_FLAG',@lease_id,@map,@event,1)
      end
      raise 'local victory flag reverted before ack' unless $game_self_switches[key]
      end # victory only
      proof=[@lease_id,@join[:offer],@acked_seq,bag_rev,char_rev]
      if @victory[:ack_proof]
        raise 'reverse ACK retry proof changed' unless @victory[:ack_uncertain] && proof==@victory[:ack_proof]
        return join_fatal('reverse ACK receipt remains uncertain') if @victory[:ack_attempts]>=2
        log('REVERSE_VICTORY_ACK_RETRY',*proof)
      else
        @victory[:ack_proof]=proof
      end
      @victory[:ack_attempts]=(@victory[:ack_attempts]||0)+1
      send_control(:settle_ack,['reverse_settle_ack']+proof)
    when 'retired'
      raise 'both reverse acknowledgments missing' unless h[9,2]==['1','1']
      proof=[@lease_id,@join[:offer],@acked_seq,bag_rev,char_rev]
      expected_flag=@victory[:result]==0
      raise 'retired partial recovery changed' if @victory[:partial] && @partial[:dead_slot]==2 && !partial_recovery_equal?(true)
      raise 'retired reverse ACK proof changed' unless @victory[:ack_proof]==proof && @victory[:flag_applied] && $game_self_switches[[@map,@event,'D']]==expected_flag
      if !expected_flag
        raise 'retired native nonvictory result moved' unless @victory[:host_only] ? host_only_local_nonvictory_equal? : death_local_result_equal?
      end
      expected=@victory[:guest]
      raise 'retired guest state no longer exact' unless BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==expected[:bag] && BS2CoopGuestCharacter.capture($game_party.leader,@owner)==expected[:character]
      marker=@victory[:host_only] ? 'REVERSE_HOST_ONLY_BOTH_ACKED' : (@victory[:partial] ? 'REVERSE_PARTIAL_BOTH_ACKED' : (@victory[:result]==2 ? 'REVERSE_DEATH_BOTH_ACKED' : 'REVERSE_VICTORY_BOTH_ACKED'))
      log(marker,@lease_id,@join[:offer],bag_rev,char_rev)
      @join=nil;@victory=nil;@death=nil;@partial=nil;@owner_transition=nil;@owner_departure=nil;@owner_escape_ratio=nil;@owner_escape_preemptive=false;@owner_rejoin_retry_at=nil
    end
  rescue StandardError=>e
    join_fatal('victory settlement '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.settlement_holding?
    action_enabled? && @join && [:settling,:fatal].include?(@join[:stage])
  end
end

if defined?(Scene_Battle) && Scene_Battle.method_defined?(:start_actor_command_selection)
  class Scene_Battle
    alias_method :bs2_reverse_action_actor_selection,:start_actor_command_selection
    def start_actor_command_selection(*args,&block)
      r=bs2_reverse_action_actor_selection(*args,&block)
      BS2CoopReverseOwner.remote_actor_selected(self)
      r
    end
  end
end
if defined?(Game_Party) && Game_Party.method_defined?(:gain_gold)
  class Game_Party
    alias_method :bs2_reverse_native_gold,:gain_gold
    def gain_gold(n,*args,&block)
      result=bs2_reverse_native_gold(n,*args,&block)
      BS2CoopReverseOwner.record_victory_gold(n) if equal?($game_party)
      result
    end
  end
end
if defined?(BattleManager)
  class << BattleManager
    alias_method :bs2_reverse_reward_gold,:gain_gold
    def gain_gold(*args,&block)
      BS2CoopReverseOwner.reward_gold{bs2_reverse_reward_gold(*args,&block)}
    end
    alias_method :bs2_reverse_reward_drops,:gain_drop_items
    def gain_drop_items(*args,&block)
      BS2CoopReverseOwner.reward_drops{bs2_reverse_reward_drops(*args,&block)}
    end
  end
end
# Wrap after all mods load, including solo map/finish and shared state.
class << DataManager
  alias_method :bs2_reverse_action_init,:init
  def init(*args,&block)
    r=bs2_reverse_action_init(*args,&block)
    if ENV['BS2_REVERSE_ACTION_PRIVATE']=='1'
      Scene_Map.class_eval do
        unless method_defined?(:bs2_reverse_settlement_map_update)
          alias_method :bs2_reverse_settlement_map_update,:update
          def update(*args,&block)
            if BS2CoopReverseOwner.host_only_holding?
              update_basic
              BS2CoopReverseOwner.host_only_tick
              return
            end
            if BS2CoopReverseOwner.partial_holding?
              update_basic
              BS2CoopReverseOwner.partial_tick
              return
            elsif BS2CoopReverseOwner.partial_running?
              r=bs2_reverse_settlement_map_update(*args,&block)
              BS2CoopReverseOwner.partial_tick
              return r
            end
            if BS2CoopReverseOwner.death_holding?
              update_basic
              BS2CoopReverseOwner.death_tick
              return
            elsif BS2CoopReverseOwner.death_running?
              r=bs2_reverse_settlement_map_update(*args,&block)
              BS2CoopReverseOwner.death_tick
              return r
            end
            if BS2CoopReverseOwner.settlement_holding?
              update_basic
              BS2CoopReverseOwner.settlement_tick
              return
            end
            bs2_reverse_settlement_map_update(*args,&block)
          end
        end
      end
    end
    r
  end
end
# Private parity escape: the real guest remains native owner. Only an
# accepted remote clone escape can leave; the local owner is never moved.
module BS2CoopReverseOwner
  def self.parity_escape_enabled?
    action_enabled? && ENV['BS2_REVERSE_ESCAPE_PRIVATE']=='1'
  end
  def self.read_parity_status
    path=File.join(IPC,'reverse-parity.tsv')
    return nil if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f|f.read(513)}
    return nil unless raw && raw.bytesize<=512 && raw[-1,1]=="\n" && raw.ascii_only?
    h=raw.strip.split("\t",-1)
    return nil unless h.length==19 && h[0,4]==['BS2REVPAR1','online','2','1'] && ['-1','0','2'].include?(h[6])
    return nil unless ([4,5]+(7..18).to_a).all?{|i| h[i]=~/\A[0-9]{1,16}\z/ && (0..MAX_SEQ).include?(h[i].to_i)}
    {:lease=>h[4].to_i,:offer=>h[5].to_i,:settlement_result=>h[6].to_i,:defeat_proof=>h[7].to_i,:attempt=>h[8,3].map{|v|v.to_i},
      :result=>h[11,4].map{|v|v.to_i},:last=>h[15,4].map{|v|v.to_i}}
  rescue IOError,SystemCallError
    nil
  end
  def self.capture_host_escape_chance
    @host_escape_ratio=nil
    ratio=BattleManager.instance_variable_get(:@escape_ratio)
    @host_escape_ratio=ratio.to_f if ratio.is_a?(Numeric) && ratio.to_f.finite?
    @host_escape_preemptive=!!BattleManager.instance_variable_get(:@preemptive)
  end
  def self.escape_available_for?(actor)
    return false unless parity_escape_enabled? && @join && @join[:candidate] &&
      actor && actor.equal?(@join[:candidate][:actor]) && actor.alive? &&
      BattleManager.respond_to?(:can_escape?) && BattleManager.can_escape? && !@host_escape_ratio.nil?
    if owner_departed?
      return host_only_terminal_enabled? && !@owner_transition && !$game_troop.all_dead? && $game_party.battle_members.map{|a|a.id}==[actor.id]
    end
    owner=$game_actors[@owner]
    owner && owner.alive? && $game_party.battle_members.include?(owner)
  end
  def self.escape_protocol_active?
    parity_escape_enabled? && (@escape || (@remote_input && [:finish_pending,:accepted].include?(@remote_input[:stage]) && @remote_input[:choice] && @remote_input[:choice][0]==:escape))
  end
  def self.escape_status_identity?(s)
    s && s[:lease]==@lease_id && s[:map]==@map && s[:event]==@event && s[:troop]==@troop &&
      s[:owner]==@owner && @origin==[s[:map],s[:x],s[:y]]
  end
  def self.begin_escape_report(scene,r,s,p)
    validate_remote(r)
    a=r[:actor];j=@join
    raise 'native escape proof not accepted' unless p && p[:lease]==@lease_id && p[:offer]==j[:offer] && p[:attempt]==[r[:id],a.id,@acked_seq]
    raise 'native escape unsafe subject' if scene.instance_variable_get(:@subject).equal?(a)
    raise 'native escape owner missing' unless $game_party.battle_members.map{|v|v.id}==[@owner,a.id]
    baseline=native_snapshot
    # Same initialized native probability and actor-specific native callbacks
    # already used by the existing host-authority separate escape path.
    # No group BattleManager.process_escape/abort/end, and no retry of RNG.
    success=@host_escape_preemptive || rand<@host_escape_ratio
    Sound.play_escape if defined?(Sound) && Sound.respond_to?(:play_escape)
    a.escape_failed_state_turn_count if !success && a.respond_to?(:escape_failed_state_turn_count)
    a.escape_failed_reset_ap if a.respond_to?(:escape_failed_reset_ap)
    a.ap=0 if a.respond_to?(:ap=)
    a.clear_actions
    a.on_battle_end if success
    @host_escape_ratio+=0.1 unless success
    raise 'escape changed native owner/troop/bag' unless native_snapshot==baseline
    @escape={:stage=>:report_pending,:input=>r[:id],:actor=>a,:offer=>j[:offer],:seq=>@acked_seq,
      :success=>success,:baseline=>baseline}
    fields=['reverse_escape_report',@lease_id,j[:offer],@acked_seq,r[:id],a.id,success ? 1 : 0,1]
    rows=[]
    if success
      raise 'escaped clone not living after callback' unless a.alive?
      part={:character=>BS2CoopGuestCharacter.capture(a,j[:candidate][:profile][:character][:template]),
        :bag=>BS2CoopGuestInventory.copy_bag(j[:candidate][:bag])}
      fields+=BS2CoopGuestCharacter::FIELDS.map{|k|part[:character][k]}+[part[:bag][:gold]]
      rows=settlement_rows(part)
      owner=$game_actors[@owner]
      enemies=$game_troop.members.map{|b|row(b,false)}
      rows<<['T',row(owner,true),enemies.empty? ? '-' : enemies.join('|')]
      @escape[:part]=part
    end
    log('REVERSE_NATIVE_HOST_ESCAPE_ROLL',@lease_id,j[:offer],r[:id],a.id,success ? 1 : 0,$game_troop.object_id,
      $game_troop.members.map{|b|[b.object_id,b.hp,b.respond_to?(:ap) ? b.ap : 0].join(':')}.join(','))
    send_control(:escape_report,fields,rows)
  rescue StandardError=>e
    join_fatal('native escape roll '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.escape_protocol_tick(scene,r,s)
    return unless r && escape_status_identity?(s)
    pump
    return if @pending || !@queue.empty?
    p=read_parity_status
    return unless p && p[:lease]==@lease_id
    if !@escape
      return unless r[:stage]==:accepted && r[:choice]==[:escape,-1] && s[:seq]==@acked_seq &&
        s[:offer]==@join[:offer] && s[:host]==r[:actor].id &&
        (s[:phase]=='joined' && !s[:paused] || s[:phase]=='held' && s[:outcome]=='disconnected')
      return unless p[:offer]==@join[:offer] && p[:attempt]==[r[:id],r[:actor].id,@acked_seq]
      return begin_escape_report(scene,r,s,p)
    end
    e=@escape
    return unless [:report_acked,:receipt_uncertain].include?(e[:stage])
    final_seq=e[:seq]+(e[:success] ? 2 : 1)
    if e[:success]
      key=[@lease_id,e[:offer],final_seq,e[:input]]
      # An immutable result or its exact import ACK proves server acceptance.
      # The owner native scene is held until then; no partial detachment.
      proof=(s[:phase]=='escape_committed' && s[:offer]==e[:offer] && p[:result]==key) ||
            (s[:phase]=='watching' && s[:offer]==0 && p[:last]==key)
      return unless proof && s[:seq]==final_seq && p[:attempt]==[0,0,0]
      @acked_seq=final_seq if e[:stage]==:receipt_uncertain
      raise 'escaped report sequence mismatch' unless @acked_seq==final_seq
      return detach_confirmed_escape(scene,e)
    end
    return unless e[:stage]==:report_acked && @acked_seq==final_seq && s[:seq]==final_seq && p[:attempt]==[0,0,0]
    return join_fatal('remote escape failed while disconnected') unless s[:phase]=='joined' && !s[:paused] && s[:offer]==e[:offer]
    raise 'failed escape changed native owner/troop/bag' unless native_snapshot==e[:baseline] && $game_party.battle_members.include?(e[:actor])
    @escape=nil;@remote_input=nil
    log('REVERSE_NATIVE_HOST_ESCAPE_FAILED',@lease_id,e[:offer],e[:input],e[:actor].id,final_seq,$game_troop.object_id,
      $game_troop.members.map{|b|[b.object_id,b.hp,b.respond_to?(:ap) ? b.ap : 0].join(':')}.join(','))
    scene.send(:turn_start)
  rescue StandardError=>e
    join_fatal('escape protocol '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.detach_confirmed_escape(scene,e)
    j=@join;a=e[:actor]
    raise 'escape owner changed before detachment' unless native_snapshot==e[:baseline] && j[:candidate][:actor].equal?(a)
    raise 'escape subject changed before detachment' if scene.instance_variable_get(:@subject).equal?(a)
    # Remove only this real clone from native turn list; no replacement troop,
    # no owner/foe ATB reinitialization, and no guest victory/reward path.
    battlers=BattleManager.instance_variable_get(:@action_battlers)
    battlers.delete_if{|b|b.equal?(a)} if battlers.is_a?(Array)
    rollback_clone(j)
    raise 'escaped clone still in party/registry' unless $game_party.all_members.map{|v|v.id}==[@owner] &&
      $game_party.battle_members.map{|v|v.id}==[@owner] && $game_actors.instance_variable_get(:@data)[a.id].nil?
    raise 'escaped native owner/troop/bag changed' unless native_snapshot==e[:baseline]
    [:@status_window,:@actor_window].each do |iv|
      w=scene.instance_variable_get(iv);w.refresh if w && w.respond_to?(:refresh)
    end
    @escaped_lane={:offer=>e[:offer],:actor=>a.id,:seq=>@acked_seq,:input=>e[:input]}
    @ignored_offer=e[:offer];@escape=nil;@remote_input=nil;@joined_paused=false
    j[:stage]=:detaching
    log('REVERSE_NATIVE_HOST_ESCAPE_DETACHED',@lease_id,e[:offer],e[:input],a.id,@acked_seq,$game_troop.object_id,
      $game_troop.members.map{|b|[b.object_id,b.hp,b.respond_to?(:ap) ? b.ap : 0].join(':')}.join(','))
    scene.send(:turn_start)
    @join=nil
  rescue StandardError=>e
    join_fatal('escape detach '+e.class.to_s+' '+e.message.to_s[0,100])
  end
end
# Guest-owner handoff is not implemented. Do not expose a group escape
# while a remote actor participates. Outside the private joined lane use
# the original native commands unchanged (including after host detaches).
if defined?(Scene_Battle) && Scene_Battle.method_defined?(:command_escape)
  class Scene_Battle
    alias_method :bs2_reverse_parity_owner_escape,:command_escape
    def command_escape(*args,&block)
      if BS2CoopReverseOwner.owner_escape_enabled? && BS2CoopReverseOwner.action_live?
        return if BS2CoopReverseOwner.begin_owner_escape(self)
        Sound.play_buzzer if defined?(Sound) && Sound.respond_to?(:play_buzzer)
        @party_command_window.activate if @party_command_window && @party_command_window.current_symbol==:escape
        @actor_command_window.activate if @actor_command_window && @actor_command_window.current_symbol==:escape && BattleManager.actor && BattleManager.actor.id==BS2CoopReverseOwner.instance_variable_get(:@owner)
        return
      end
      if (BS2CoopReverseOwner.parity_escape_enabled? || BS2CoopReverseOwner.parity_death_enabled?) && BS2CoopReverseOwner.action_live?
        Sound.play_buzzer if defined?(Sound) && Sound.respond_to?(:play_buzzer)
        @party_command_window.activate if @party_command_window
        return
      end
      bs2_reverse_parity_owner_escape(*args,&block)
    end
  end
end
[defined?(Window_PartyCommand) ? Window_PartyCommand : nil,defined?(Window_ActorCommand) ? Window_ActorCommand : nil].compact.each do |klass|
  next unless klass.method_defined?(:make_command_list)
  klass.class_eval do
    alias_method :bs2_reverse_parity_command_list,:make_command_list
    def make_command_list(*args,&block)
      r=bs2_reverse_parity_command_list(*args,&block)
      if BS2CoopReverseOwner.action_live? && @list && (BS2CoopReverseOwner.owner_departed? || !BS2CoopReverseOwner.owner_escape_enabled? && (BS2CoopReverseOwner.parity_escape_enabled? || BS2CoopReverseOwner.parity_death_enabled?))
        @list.each{|entry|entry[:enabled]=false if entry[:symbol]==:escape}
      end
      r
    end
  end
end
# Private native both-dead parity. The host executes its own common11 in its
# actual map runtime; this process settles only the real guest's recovery.
module BS2CoopReverseOwner
  def self.parity_death_enabled?
    action_enabled? && ENV['BS2_REVERSE_DEATH_PRIVATE']=='1'
  end
  def self.pre_native_defeat
    return unless parity_death_enabled? && action_live? && !owner_departed?
    j=@join
    actors=$game_party.battle_members
    raise 'native both-dead roster is not exact' unless actors.map{|a|a.id}==[@owner,j[:candidate][:id]] && actors.all?{|a|a.hp==0 && a.dead?}
    raise 'remote selection/escape pending during native defeat' if @remote_input || @escape || @death
    raise 'unreviewed native death encounter' unless reviewed_encounter?(@map,@event,@troop)
    # Flush the actual killing action before the immediate all-HP0 stats and
    # proof. Native process_defeat may restore HP1 before battle_end(2).
    action_after(@action_in_flight) if @action_in_flight
    raise 'native all-dead stats capture failed' unless capture_stats(:pre_defeat_stats)
    raise 'native defeat proof queue failed' unless enqueue(:defeat_proof,['defeat_proof',j[:candidate][:id],@event,1])
    @death={:stage=>:proof_queued,:actor_ids=>actors.map{|a|a.id},:troop=>$game_troop.object_id}
    log('REVERSE_NATIVE_BOTH_DEAD_PROOF_CAPTURED',@lease_id,j[:offer],@owner,j[:candidate][:id],actors.map{|a|a.hp}.join(','),@death[:troop])
  rescue StandardError=>e
    join_fatal('native defeat proof '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.prepare_reverse_death
    j=@join;d=@death
    return join_fatal('native defeat not proven') unless d && d[:stage]==:proof_queued && j[:candidate] && d[:actor_ids]==[@owner,j[:candidate][:id]] && d[:troop]==$game_troop.object_id
    raise 'native defeat incorrectly awarded loot' if @gold_done || @reward_roll
    raise 'native defeat owner/clone roster lost' unless $game_party.all_members.map{|a|a.id}==d[:actor_ids] && $game_party.leader.id==@owner
    a=j[:candidate][:actor]
    battlers=BattleManager.instance_variable_get(:@action_battlers)
    battlers.delete_if{|b|b.equal?(a)} if battlers.is_a?(Array)
    # The clone must never be in the actual guest's common11, death inventory,
    # bonfire transfer or persisted snapshot. No host death simulated here.
    rollback_clone(j)
    raise 'native defeat clone still registered' unless $game_party.all_members.map{|v|v.id}==[@owner] && $game_actors.instance_variable_get(:@data)[a.id].nil?
    d[:stage]=:await_end; j[:stage]=:death_pending
    log('REVERSE_DEATH_CLONE_REMOVED_BEFORE_COMMON11',@lease_id,j[:offer],a.id,$game_party.leader.hp)
  rescue StandardError=>e
    join_fatal('native defeat detach '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.death_holding?
    parity_death_enabled? && @join && [:death_pending,:death_rejected].include?(@join[:stage])
  end
  def self.death_running?
    parity_death_enabled? && @join && @join[:stage]==:death_running
  end
  def self.death_flags_equal?
    @death && @death[:flags] && @death[:flags].all?{|parts,v|BS2Progress.local_value(parts)==v}
  end
  def self.death_result_allowed?(part)
    c=part[:character];b=part[:bag];old=@death[:base_character];base=@death[:base_bag]
    return false unless c && b && old && base && c[:hp]>0 && [:template,:class_id,:level,:exp,:equips].all?{|k|c[k]==old[k]} && b[:gold]<=base[:gold]
    [:item,:weapon,:armor].all? do |kind|
      b[kind].all? do |id,n|
        was=base[kind].fetch(id,0)
        n<=was || (kind==:item && ([1,2].include?(id) && n<=99 || id==17 && n<=99 && n<=was+1))
      end
    end
  end
  def self.death_local_result_equal?
    @death && @death[:final_location] && @death[:final_location]==[$game_map.map_id,$game_player.x,$game_player.y] && death_flags_equal? &&
      $game_party.all_members.map{|a|a.id}==[@owner]
  end
  def self.death_fail(reason)
    # Before submitting any typed result, no commit is possible; restore
    # the actual local pre-common snapshot, then hold. A possibly committed
    # settlement is not rolled back blindly. Ordinary play remains blocked.
    p=BS2CoopSolo.instance_variable_get(:@local)
    if @death && !@death[:guest_part_sent] && p && p[:death_before]
      BS2CoopSolo.restore_defeat_snapshot(p)
    end
    join_fatal('native guest death '+reason)
  rescue StandardError=>e
    join_fatal('native guest death rollback '+e.class.to_s)
  end
  def self.death_tick
    return unless @death && @join && !@disabled
    d=@death;j=@join
    if j[:stage]==:death_rejected
      s=read_status
      data=read_escrow_file('reverse-settlement.tsv','BS2REVSET1',j[:offer],512)
      return unless d[:explicit_rejected] && s && data && s[:lease]==@lease_id && s[:offer]==j[:offer] && s[:seq]==@acked_seq && s[:phase]=='settlement_required'
      h,rows=data
      return unless rows.empty? && h.length==13 && h[5]==@acked_seq.to_s && h[6]=='settlement_required' && h[8]=='0'
      d[:guest_part_sent]=false
      return death_fail('server explicitly rejected unstaged recovery')
    elsif j[:stage]==:death_pending
      pump
      return unless @end_acked && !@pending && @queue.empty? && d[:proof_seq] && d[:proof_seq]<@acked_seq
      s=read_status;p=read_parity_status
      return unless s && p && s[:lease]==@lease_id && s[:offer]==j[:offer] && s[:seq]==@acked_seq &&
        s[:phase]=='settlement_required' && p[:lease]==@lease_id && p[:offer]==j[:offer] && p[:settlement_result]==2 && p[:defeat_proof]==d[:proof_seq]
      solo=BS2CoopSolo.state;local=BS2CoopSolo.instance_variable_get(:@local)
      return unless solo && local && solo[:id]==@lease_id && solo[:phase]=='active' && local[:result]==2 && BS2Progress.safe_map?
      raise 'guest common11 started before qualified proof' if local[:death_started]
      raise 'guest death unsupported map/roster' unless $game_map.map_id==@map && $game_party.all_members.map{|a|a.id}==[@owner] && !$game_self_switches[[@map,@event,'D']]
      b=BS2CoopGuestInventory.read_state;c=BS2CoopGuestCharacter.read_state
      return unless b && c && b[:bag] && c[:character] && b[:revision]==solo[:bag_rev] && c[:revision]==solo[:char_rev]
      d[:base_bag]=BS2CoopGuestInventory.copy_bag(b[:bag]);d[:base_character]=c[:character]
      d[:flags]=BS2Progress::RULES.values.map{|k|[k,BS2Progress.local_value(k)]}
      d[:bonfire]=[29,30,31].map{|i|$game_variables[i]}
      raise 'original guest common11 unavailable' unless BS2CoopSolo.start_defeat_sequence(solo) && local[:death_started] && local[:death_before]
      j[:stage]=:death_running;d[:stage]=:running
      log('REVERSE_GUEST_DEATH_NATIVE_START',@map,@event,d[:base_bag][:gold],*d[:bonfire])
    elsif j[:stage]==:death_running
      local=BS2CoopSolo.instance_variable_get(:@local)
      return death_fail('native common11 state disappeared') unless local && local[:death_started]
      return unless local[:death_done] && BS2Progress.safe_map?
      raise 'native guest common11 fallback/rollback occurred' unless local[:death_before] && !local[:failed]
      actor=$game_party.leader
      part={:character=>BS2CoopGuestCharacter.capture(actor,@owner),:bag=>BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)}
      raise 'native guest common11 result invalid' unless actor.id==@owner && death_result_allowed?(part) && death_flags_equal? && !$game_self_switches[[@map,@event,'D']]
      d[:final_location]=[$game_map.map_id,$game_player.x,$game_player.y]
      raise 'native guest common11 failed to leave encounter' if d[:final_location][0]==@map
      @victory={:guest=>part,:result=>2}
      j[:stage]=:settling;d[:stage]=:settling
      log('REVERSE_GUEST_DEATH_NATIVE_DONE',@map,*d[:final_location],actor.hp,part[:bag][:gold])
    end
  rescue StandardError=>e
    death_fail(e.class.to_s+' '+e.message.to_s[0,100])
  end
end
if defined?(BattleManager) && BattleManager.respond_to?(:process_defeat)
  class << BattleManager
    alias_method :bs2_reverse_parity_process_defeat,:process_defeat
    def process_defeat(*args,&block)
      BS2CoopReverseOwner.pre_native_defeat
      bs2_reverse_parity_process_defeat(*args,&block)
    end
  end
end
# Narrow original Raise (skill 33, native one-dead-ally scope) only.
# No arbitrary skills, artificial HP restoration or action for a dead actor.
module BS2CoopReverseOwner
  def self.parity_raise_enabled?
    action_enabled? && ENV['BS2_REVERSE_RAISE_PRIVATE']=='1'
  end
  def self.private_raise34_enabled?
    parity_raise_enabled? && ENV['BS2_REVERSE_RAISE34_PRIVATE']=='1'
  end
  # Original scope10 chooses all dead battle members natively; in the
  # reviewed two-participant roster only the real owner may be dead.
  def self.remote_raise34_targets(a)
    return [] unless private_raise34_enabled? && action_live? && @join[:candidate] &&
      a.equal?(@join[:candidate][:actor]) && a.alive? && ![a.attack_skill_id,a.guard_skill_id].include?(34)
    f=@join[:candidate][:profile][:fidelity];learned=a.instance_variable_get(:@skills)
    return [] unless f[:learned].include?(34) && f[:skills].include?(34) && learned.is_a?(Array) &&
      learned.include?(34) && a.skills.any?{|v|v.id==34}
    item=$data_skills[34]
    return [] unless item.is_a?(RPG::Skill) && item.id==34 && item.scope==10 && item.occasion==1 &&
      item.stype_id==1 && item.mp_cost==50 && item.tp_cost==0 && item.hit_type==0 && item.success_rate==100 &&
      item.repeats==1 && item.tp_gain==0 && item.speed==0 && item.required_wtype_id1==0 && item.required_wtype_id2==0 &&
      item.note.empty? && item.damage.type==3 && item.damage.element_id==0 && item.damage.variance==20 && item.damage.critical==false &&
      item.effects.map{|e|[e.code,e.data_id,e.value1,e.value2]}==[[22,1,1.0,0.0]] &&
      item.for_dead_friend? && !item.need_selection?
    formula=item.damage.formula
    return [] unless formula.is_a?(String) && formula.bytesize<=128 &&
      formula =~ /\A(?:[0-9.()+*\/\-\s]|[ab]\.(?:atk|def|mat|mdf|agi|luk|mhp|mmp|hp|mp))+\z/
    return [] unless item.item_cost==0 && a.skill_gold_cost(item)==0 && a.skill_hp_cost(item)==0 &&
      a.skill_mp_cost(item)==50 && a.skill_tp_cost(item)==0 && a.mp>=50 && a.usable?(item)
    actors=$game_party.battle_members
    return [] unless actors.length==2 && actors[0].id==@owner && actors[1].equal?(a) &&
      actors[0].dead? && actors[0].hp==0 && actors[0].index==0 && a.index==1
    [-1]
  rescue StandardError
    []
  end
  def self.remote_raise_targets(a)
    return [] unless parity_raise_enabled? && action_live? && @join[:candidate] && a.equal?(@join[:candidate][:actor]) && a.alive?
    item=$data_skills[33]
    return [] unless item && item.scope==9 && @join[:candidate][:profile][:fidelity][:skills].include?(33) &&
      a.skills.any?{|v|v.id==33} && a.usable?(item)
    # The living host may raise only the actual guest owner, not its own
    # clone, a reserve actor, or an arbitrary client-provided target index.
    $game_party.battle_members.select{|v|v.id==@owner && v.dead? && v.hp==0}.map{|v|v.index}.uniq.sort
  end
  def self.release_dead_reverse_input(scene)
    return false unless spectator_enabled? && action_live? && !@remote_input
    a=BattleManager.actor
    return false unless a && a.dead? && $game_party.battle_members.include?(a) && $game_party.battle_members.any?{|v|v.alive?}
    wins=[:@actor_command_window,:@party_command_window,:@skill_window,:@item_window,:@actor_window,:@enemy_window].map{|iv|scene.instance_variable_get(iv)}.compact
    return false unless wins.any?{|w|w.active}
    a.clear_actions
    wins.each{|w|w.deactivate;w.close}
    BattleManager.clear_actor
    scene.send(:refresh_status)
    capture_stats(:dead_input_stats)
    log('REVERSE_DEAD_ACTOR_INPUT_RELEASED',@lease_id,a.id)
    scene.send(:start_party_command_selection)
    true
  rescue StandardError=>e
    join_fatal('dead actor input '+e.class.to_s+' '+e.message.to_s[0,100])
    true
  end
  def self.dispose_spectator(scene)
    sprite=scene.instance_variable_get(:@bs2_reverse_owner_spectator)
    return unless sprite
    sprite.bitmap.dispose if sprite.bitmap && !sprite.bitmap.disposed?
    sprite.dispose unless sprite.disposed?
    scene.instance_variable_set(:@bs2_reverse_owner_spectator,nil)
  end
  def self.spectator_tick(scene)
    return unless spectator_enabled?
    a=action_live? && $game_actors[@owner]
    clone=action_live? && @join[:candidate][:actor]
    spectating=a && clone && a.dead? && clone.alive?
    sprite=scene.instance_variable_get(:@bs2_reverse_owner_spectator)
    if spectating && !sprite
      sprite=Sprite.new;bitmap=Bitmap.new([Graphics.width-16,280].min,28)
      sprite.bitmap=bitmap;sprite.x=8;sprite.y=8;sprite.z=500
      bitmap.fill_rect(0,0,bitmap.width,bitmap.height,Color.new(0,0,0,185));bitmap.font.size=16
      bitmap.draw_text(0,0,bitmap.width,bitmap.height,'Spectating - wait for revival',1)
      scene.instance_variable_set(:@bs2_reverse_owner_spectator,sprite)
      log('REVERSE_GUEST_SPECTATING',@lease_id,@owner)
    elsif !spectating && sprite
      dispose_spectator(scene)
      log('REVERSE_GUEST_SPECTATING_END',@lease_id,@owner)
    end
  rescue StandardError=>e
    log('REVERSE_SPECTATOR_UI_ERROR',e.class)
  end
end
if defined?(Scene_Battle) && Scene_Battle.method_defined?(:terminate)
  class Scene_Battle
    alias_method :bs2_reverse_raise_terminate,:terminate
    def terminate(*args,&block)
      BS2CoopReverseOwner.dispose_spectator(self)
      bs2_reverse_raise_terminate(*args,&block)
    end
  end
end
# Private partial native victory: one actual player stayed dead until the
# original engine won. Both receive their original independent reward first;
# only the actual dead process runs common11. No clone is ever respawned here.
module BS2CoopReverseOwner
  def self.partial_enabled?
    action_enabled? && ENV['BS2_REVERSE_PARTIAL_PRIVATE']=='1'
  end
  def self.spectator_enabled?
    parity_raise_enabled? || partial_enabled?
  end
  def self.pre_native_partial_victory
    return unless partial_enabled? && action_live? && !owner_departed?
    actors=$game_party.battle_members
    raise 'partial victory roster not exact' unless actors.map{|a|a.id}==[@owner,@join[:candidate][:id]]
    dead=actors.select{|a|a.dead? && a.hp==0}
    return if dead.empty?  # actual Raise before victory uses normal both-alive path
    raise 'native partial victory not exactly one dead' unless dead.length==1 && actors.count{|a|a.alive? && a.hp>0}==1
    raise 'native partial victory enemies not defeated' unless !$game_troop.members.empty? && $game_troop.members.all?{|e|e.hp==0}
    raise 'native partial victory input unresolved' if @remote_input || @escape || @partial
    @partial={:stage=>:native_pre,:dead_actor=>dead[0].id,:dead_slot=>dead[0].id==@owner ? 2 : 1,
      :actor_identity=>actors.map{|a|[a.id,a.object_id]},:troop=>$game_troop.object_id,
      :enemy_identity=>$game_troop.members.map{|e|[e.object_id,e.hp]}}
    log('REVERSE_NATIVE_PARTIAL_VICTORY_PRE',@lease_id,@join[:offer],@partial[:dead_slot],@partial[:dead_actor],actors.map{|a|a.hp}.join(','),@partial[:troop])
  rescue StandardError=>e
    join_fatal('partial native victory start '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.capture_partial_pre_end
    p=@partial;actors=$game_party.battle_members
    raise 'native partial victory proof no longer exact' unless p && p[:stage]==:native_pre &&
      actors.map{|a|[a.id,a.object_id]}==p[:actor_identity] && $game_troop.object_id==p[:troop] &&
      $game_troop.members.map{|e|[e.object_id,e.hp]}==p[:enemy_identity] &&
      actors.count{|a|a.dead? && a.hp==0 && a.id==p[:dead_actor]}==1 && actors.count{|a|a.alive? && a.hp>0}==1
    # Queue immediate all-enemy-0/one-actor-0 stats -> proof -> original end0.
    # No final cleanup HP1 stats or intervening action after this proof.
    raise 'partial native stats failed' unless capture_stats(:partial_victory_stats)
    raise 'partial native proof queue failed' unless enqueue(:partial_victory_proof,['partial_victory_proof',@join[:candidate][:id],p[:dead_actor],@event,1])
    p[:stage]=:proof_queued
    log('REVERSE_NATIVE_PARTIAL_PROOF_CAPTURED',@lease_id,@join[:offer],p[:dead_actor],actors.map{|a|a.hp}.join(','))
  rescue StandardError=>e
    join_fatal('partial native proof '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.prepare_partial_victory
    j=@join;p=@partial
    raise 'native partial reward proof unavailable' unless p && p[:stage]==:proof_queued && !@remote_input && @gold_done && @reward_roll && @host_final_bag
    a=j[:candidate][:actor];owner=$game_actors[@owner]
    raise 'native partial actor identity changed' unless $game_party.all_members.map{|v|[v.id,v.object_id]}==p[:actor_identity] && $game_party.leader.equal?(owner)
    dead=p[:dead_slot]==1 ? a : owner;survivor=p[:dead_slot]==1 ? owner : a
    raise 'native post-victory dead actor not engine HP1' unless dead.hp==1 && survivor.alive? && survivor.hp>0
    p[:host]={:character=>BS2CoopGuestCharacter.capture(a,j[:candidate][:profile][:character][:template]),:bag=>@host_final_bag}
    p[:guest]={:character=>BS2CoopGuestCharacter.capture(owner,@owner),:bag=>BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)}
    rollback_clone(j)
    raise 'partial native clone not removed' unless $game_party.all_members.map{|v|v.id}==[@owner] && $game_actors.instance_variable_get(:@data)[a.id].nil?
    j[:stage]=:partial_pending;p[:stage]=:await_end
    log('REVERSE_NATIVE_PARTIAL_REWARD_CAPTURED',@lease_id,j[:offer],p[:dead_slot],p[:host][:character][:hp],p[:guest][:character][:hp],p[:host][:bag][:gold],p[:guest][:bag][:gold])
  rescue StandardError=>e
    join_fatal('native partial reward capture '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.partial_holding?
    partial_enabled? && @join && [:partial_pending,:partial_rejected].include?(@join[:stage])
  end
  def self.partial_running?
    partial_enabled? && @join && @join[:stage]==:partial_death_running
  end
  def self.read_partial_status
    path=File.join(IPC,'reverse-partial.tsv')
    return nil if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f|f.read(513)}
    return nil unless raw && raw.bytesize<=512 && raw[-1,1]=="\n" && raw.ascii_only?
    h=raw.strip.split("\t",-1)
    return nil unless h.length==16 && h[0,4]==['BS2REVPART1','online','2','1'] && h[4]==@lease_id.to_s && h[5]==@join[:offer].to_s && h[11,3].all?{|v|['0','1'].include?(v)}
    return nil unless [6,8,9,10,14,15].all?{|i|h[i]=~/\A[0-9]{1,16}\z/ && (0..MAX_SEQ).include?(h[i].to_i)}
    {:seq=>h[6].to_i,:phase=>h[7],:dead_slot=>h[8].to_i,:dead_actor=>h[9].to_i,:proof=>h[10].to_i,
      :partial_reward_host=>h[11]=='1',:partial_reward_guest=>h[12]=='1',:partial_death_finish=>h[13]=='1',
      :bag_rev=>h[14].to_i,:char_rev=>h[15].to_i}
  rescue IOError,SystemCallError
    nil
  end
  def self.partial_reward_matches?(status,part)
    data=read_escrow_file('reverse-partial-reward.tsv','BS2REVPREWARD1',@join[:offer],65536)
    return false unless data
    h,rows=data
    expected=['BS2REVPREWARD1','online',2,@lease_id,@join[:offer],@acked_seq,@partial[:proof_seq],2,status[:bag_rev],status[:char_rev]]+
      BS2CoopGuestCharacter::FIELDS.map{|k|part[:character][k]}+[part[:bag][:gold]]
    h==expected.map{|v|v.to_s} && rows.sort==settlement_rows(part).map{|row|row.join("\t")}.sort
  end
  def self.partial_local_guest_part
    actor=$game_party.leader
    {:character=>BS2CoopGuestCharacter.capture(actor,@owner),:bag=>BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)}
  end
  def self.partial_flags_equal?(d_value=nil)
    p=@partial
    return false unless p && p[:flags]
    p[:flags].all? do |parts,v|
      if parts==[@map,@event,'D'] && d_value==:ignore_commit_d
        true
      elsif parts==[@map,@event,'D'] && d_value==true
        BS2Progress.local_value(parts)==true
      else
        BS2Progress.local_value(parts)==v
      end
    end
  end
  def self.partial_recovery_equal?(expected_d)
    @partial && @partial[:final_location] && @partial[:final_location]==[$game_map.map_id,$game_player.x,$game_player.y] &&
      $game_party.all_members.map{|a|a.id}==[@owner] && partial_flags_equal?(expected_d.nil? ? :ignore_commit_d : expected_d)
  end
  def self.partial_recovery_allowed?(part)
    base=@partial[:guest];c=part[:character];b=part[:bag]
    return false unless c[:hp]>0 && [:template,:class_id,:level,:exp,:equips].all?{|k|c[k]==base[:character][k]} && b[:gold]<=base[:bag][:gold]
    [:item,:weapon,:armor].all? do |kind|
      b[kind].all? do |id,n|
        was=base[:bag][kind].fetch(id,0)
        n<=was || (kind==:item && ([1,2].include?(id) && n<=99 || id==17 && n<=99 && n<=was+1))
      end
    end
  end
  def self.start_partial_guest_common11(status)
    p=@partial;local=BS2CoopSolo.instance_variable_get(:@local);solo=BS2CoopSolo.state
    return unless solo && local && solo[:id]==@lease_id && solo[:phase]=='active' && local[:result]==0 && BS2Progress.safe_map?
    raise 'partial guest native state already used' if local[:death_started] || local[:death_before]
    raise 'partial guest not exact postreward HP1' unless $game_map.map_id==@map && $game_party.all_members.map{|a|a.id}==[@owner] && $game_party.leader.hp==1 && partial_local_guest_part==p[:guest] && !$game_self_switches[[@map,@event,'D']]
    return unless partial_reward_matches?(status,p[:guest])
    common=$data_common_events[11]
    raise 'original guest common11 missing' unless common && common.list && $game_map.interpreter
    p[:flags]=BS2Progress::RULES.values.map{|k|[k,BS2Progress.local_value(k)]}
    p[:bonfire]=[29,30,31].map{|i|$game_variables[i]}
    # Same actual native local snapshot and interpreter used by solo defeat.
    # Keep the original result0; don't fabricate result2 to call its helper.
    local[:death_before]=Marshal.dump(DataManager.make_save_contents)
    local[:death_started]=true;local[:death_character]=p[:guest][:character];local[:death_map]=$game_map.map_id;local[:death_gold]=$game_party.gold
    $game_map.interpreter.setup(common.list,local[:event])
    @join[:stage]=:partial_death_running;p[:stage]=:running
    log('REVERSE_GUEST_PARTIAL_COMMON11_START',@map,@event,local[:death_gold],*p[:bonfire])
  end
  def self.complete_partial_guest_common11
    p=@partial;local=BS2CoopSolo.instance_variable_get(:@local)
    raise 'native partial recovery local snapshot missing' unless local && local[:death_started]
    return unless BS2Progress.safe_map?
    BS2CoopSolo.complete_defeat_sequence unless local[:death_done]
    return unless local[:death_done]
    raise 'native partial common11 fallback/rollback occurred' unless local[:death_before] && !local[:failed]
    part=partial_local_guest_part
    raise 'native partial common11 result invalid' unless partial_recovery_allowed?(part) && partial_flags_equal? && !$game_self_switches[[@map,@event,'D']]
    p[:final_guest]=part;p[:final_location]=[$game_map.map_id,$game_player.x,$game_player.y]
    @join[:stage]=:partial_pending;p[:stage]=:death_done
    log('REVERSE_GUEST_PARTIAL_COMMON11_DONE',@map,*p[:final_location],part[:character][:hp],part[:bag][:gold])
  end
  def self.partial_fail(reason,rollback=false)
    local=BS2CoopSolo.instance_variable_get(:@local)
    if @partial && (rollback || !@partial[:death_part_sent]) && local && local[:death_before]
      BS2CoopSolo.restore_defeat_snapshot(local)
    end
    join_fatal('native partial '+reason)
  rescue StandardError=>e
    join_fatal('native partial rollback '+e.class.to_s)
  end
  def self.partial_send_part(tag,part,status)
    fields=['reverse_'+tag.to_s,@lease_id,@join[:offer],@acked_seq,@partial[:proof_seq],0,status[:bag_rev],status[:char_rev]]+
      BS2CoopGuestCharacter::FIELDS.map{|k|part[:character][k]}+[part[:bag][:gold]]
    fields+=[1,11] if tag==:partial_death_finish
    @partial[:death_part_sent]=true if tag==:partial_death_finish
    send_control(tag,fields,settlement_rows(part))
  end
  def self.partial_tick
    return unless @partial && @join && !@disabled
    p=@partial;j=@join
    return complete_partial_guest_common11 if j[:stage]==:partial_death_running
    pump
    return unless @end_acked && !@pending && @queue.empty? && p[:proof_seq] && p[:proof_seq]+1==@acked_seq
    s=read_status;status=read_partial_status
    return unless s && status && s[:lease]==@lease_id && s[:offer]==j[:offer] && s[:seq]==@acked_seq && status[:seq]==@acked_seq &&
      s[:phase]==status[:phase] && status[:dead_slot]==p[:dead_slot] && status[:dead_actor]==p[:dead_actor] && status[:proof]==p[:proof_seq]
    if j[:stage]==:partial_rejected
      return unless p[:explicit_rejected] && status[:phase]=='settlement_required' && !status[:partial_death_finish]
      return partial_fail('server explicitly rejected unstaged common11 result',true)
    end
    if p[:uncertain_tag]
      tag=p[:uncertain_tag]
      return unless status[tag] # positive immutable stage/commit proof only
      p[tag]=true;p[:uncertain_tag]=nil
      log('REVERSE_PARTIAL_RECEIPT_RECONCILED',@lease_id,j[:offer],tag)
    end
    if status[:phase]=='committed'
      return unless status[:partial_reward_host] && status[:partial_reward_guest] && status[:partial_death_finish] && p[:base_revs] && [status[:bag_rev],status[:char_rev]]==p[:base_revs].map{|v|v+1}
      guest=p[:dead_slot]==2 ? p[:final_guest] : p[:guest]
      raise 'missing exact guest final part' unless guest && partial_local_guest_part==guest
      @victory={:guest=>guest,:result=>0,:partial=>true}
      j[:stage]=:settling;p[:stage]=:committed
      log('REVERSE_PARTIAL_COMMITTED_LOCAL_READY',@lease_id,j[:offer],p[:dead_slot],guest[:character][:hp],guest[:bag][:gold])
      return settlement_tick
    end
    return unless status[:phase]=='settlement_required' && !s[:paused]
    revs=[status[:bag_rev],status[:char_rev]]
    p[:base_revs] ||= revs
    raise 'partial baseline revision changed' unless p[:base_revs]==revs
    if !status[:partial_reward_host]
      return unless !p[:partial_reward_host]
      return partial_send_part(:partial_reward_host,p[:host],status)
    end
    if !status[:partial_reward_guest]
      return unless !p[:partial_reward_guest]
      return partial_send_part(:partial_reward_guest,p[:guest],status)
    end
    return unless p[:dead_slot]==2
    if p[:stage]==:await_end
      start_partial_guest_common11(status)
    elsif p[:stage]==:death_done && !status[:partial_death_finish] && !p[:partial_death_finish]
      raise 'partial local guest recovery changed before stage' unless partial_local_guest_part==p[:final_guest] && partial_recovery_equal?(false)
      partial_send_part(:partial_death_finish,p[:final_guest],status)
    end
  rescue StandardError=>e
    partial_fail(e.class.to_s+' '+e.message.to_s[0,100])
  end
end
if defined?(BattleManager) && BattleManager.respond_to?(:process_victory)
  class << BattleManager
    alias_method :bs2_reverse_native_partial_victory,:process_victory
    def process_victory(*args,&block)
      BS2CoopReverseOwner.pre_native_partial_victory
      bs2_reverse_native_partial_victory(*args,&block)
    end
  end
end
# Private native owner-departed same-map lane. Authority is NEVER transferred.
# The original slot2 BattleManager/troop continues with only the real clone;
# the owner's native actor object/personal bag remain isolated for walking.
module BS2CoopReverseOwner
  def self.owner_escape_enabled?
    action_enabled? && ENV['BS2_REVERSE_OWNER_ESCAPE_PRIVATE']=='1' && defined?(BS2CoopReverseDepartedMap)
  end
  def self.owner_departed?
    owner_escape_enabled? && @owner_departure && @owner_departure[:confirmed] && !@owner_departure[:restored]
  end
  def self.departed_map_failed(reason)
    join_fatal('departed map '+reason.to_s[0,100])
  end
  def self.capture_owner_escape_chance
    ratio=BattleManager.instance_variable_get(:@escape_ratio)
    @owner_escape_ratio=ratio.to_f if ratio.is_a?(Numeric) && ratio.to_f.finite?
    @owner_escape_preemptive=!!BattleManager.instance_variable_get(:@preemptive)
  end
  def self.read_owner_status
    path=File.join(IPC,'reverse-owner.tsv')
    return nil if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f|f.read(513)}
    return nil unless raw && raw.bytesize<=512 && raw[-1,1]=="\n" && raw.ascii_only?
    a=raw.strip.split("\t",-1)
    return nil unless a.length==20 && a[0,4]==['BS2REVOWNER1','online','2','1'] && a[4]==@lease_id.to_s && @join && a[5]==@join[:offer].to_s
    return nil unless [8,12,17,18,19].all?{|i|['0','1'].include?(a[i])} && [6,9,11,13,14,16].all?{|i|a[i]=~/\A[0-9]{1,16}\z/ && (0..MAX_SEQ).include?(a[i].to_i)}
    {:seq=>a[6].to_i,:phase=>a[7],:present=>a[8]=='1',:transition=>a[9].to_i,:kind=>a[10],:departure=>a[11].to_i,
      :outside=>a[12]=='1',:position_seq=>a[13].to_i,:last=>a[14].to_i,:outcome=>a[15],:proof=>a[16].to_i,
      :host_only=>a[17]=='1',:host_only_finish=>a[18]=='1',:host_only_owner_confirm=>a[19]=='1'}
  rescue IOError,SystemCallError
    nil
  end
  def self.owner_lane_identity?(s,meta)
    s && meta && @join && s[:lease]==@lease_id && s[:offer]==@join[:offer] && s[:owner]==@owner && s[:host]==@join[:candidate][:id] &&
      s[:map]==@map && s[:event]==@event && s[:troop]==@troop && @origin==[s[:map],s[:x],s[:y]] && s[:seq]==meta[:seq] && s[:phase]==meta[:phase]
  end
  def self.owner_local_part(actor,bag)
    {:character=>BS2CoopGuestCharacter.capture(actor,@owner),:bag=>BS2CoopGuestInventory.canonical(bag)}
  end
  def self.owner_saved_part_equal?(d)
    d && d[:actor].equal?($game_actors[@owner]) && d[:part]==owner_local_part(d[:actor],d[:part][:bag])
  end
  def self.owner_peer_snapshot
    host=@join[:candidate][:actor]
    {:troop=>$game_troop.object_id,:host=>snapshot_battler(host),:enemies=>$game_troop.members.map{|b|snapshot_battler(b)}}
  end
  def self.owner_position
    [$game_map.map_id,$game_player.x,$game_player.y]
  end
  def self.owner_near_origin?
    p=owner_position
    @origin && p[0]==@origin[0] && (p[1]-@origin[1]).abs+(p[2]-@origin[2]).abs<=5
  end
  def self.owner_control_windows(scene)
    [:@actor_command_window,:@party_command_window,:@enemy_window,:@actor_window,:@skill_window,:@item_window].map{|iv|scene.instance_variable_get(iv)}.compact
  end
  def self.close_owner_controls(scene)
    owner_control_windows(scene).each{|w|w.deactivate;w.close unless w.disposed?}
  end
  def self.owner_escape_source(scene,actor)
    a=scene.instance_variable_get(:@actor_command_window);p=scene.instance_variable_get(:@party_command_window)
    selected=BattleManager.actor
    return a if selected && selected.equal?(actor) && a && a.current_symbol==:escape
    return p if (!selected || selected.equal?(actor)) && p && p.current_symbol==:escape
    nil
  end
  def self.begin_owner_escape(scene)
    return false unless owner_escape_enabled? && action_live? && !owner_departed? && !@owner_transition && !@remote_input && !@remote_item_pending && !@escape && !@owner_departure
    actor=$game_actors[@owner];host=@join[:candidate][:actor]
    source=owner_escape_source(scene,actor)
    return false unless source && actor && actor.alive? && host.alive? && $game_party.battle_members.map{|a|a.id}==[@owner,host.id] &&
      BattleManager.can_escape? && !@owner_escape_ratio.nil? && !$game_troop.all_dead? && owner_near_origin?
    reasons=safe_boundary_reasons(scene).reject{|r|r=='selected_action='+@owner.to_s}
    unless reasons.empty?
      log('REVERSE_OWNER_ESCAPE_LOCAL_DENIED',reasons.join(','));return false
    end
    return false unless BS2CoopReverseDepartedMap.prepare(scene,@origin)
    close_owner_controls(scene)
    @owner_transition={:kind=>:escape,:stage=>:drain,:scene=>scene,:source=>source,:actor=>actor,
      :peer=>owner_peer_snapshot,:owner=>snapshot_battler(actor),:position=>owner_position,
      :bag=>BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)}
    raise 'owner escape stats capture failed' unless capture_stats(:owner_escape_stats)
    log('REVERSE_OWNER_ESCAPE_NATIVE_SELECTED',@lease_id,@join[:offer],@owner)
    true
  rescue StandardError=>e
    join_fatal('owner escape select '+e.class.to_s+' '+e.message.to_s[0,100]) if @owner_transition
    false
  end
  def self.owner_transition_holding?
    owner_escape_enabled? && !!@owner_transition
  end
  def self.release_owner_transition(reason)
    t=@owner_transition;return false unless t
    return join_fatal('cannot release mutated owner transition') if t[:mutated] || t[:transition]
    if t[:kind]==:escape
      return join_fatal('owner escape prepare cleanup failed') unless BS2CoopReverseDepartedMap.cancel_prepare(t[:scene])
      unless t[:source].disposed?;t[:source].open;t[:source].activate;end
    else
      @owner_rejoin_retry_at=Time.now+1
    end
    @owner_transition=nil
    log('REVERSE_OWNER_TRANSITION_RELEASED',@lease_id,@join[:offer],t[:kind],reason)
    false
  rescue StandardError=>e
    join_fatal('owner transition release '+e.class.to_s)
  end
  def self.owner_transition_receipt(tag)
    t=@owner_transition
    return join_fatal('missing owner transition receipt state') unless t
    case tag
    when :owner_escape_intent
      t[:stage]=:escape_reserved
    when :owner_escape_report
      @acked_seq+=(t[:success] ? 2 : 1)
      t[:stage]=:escape_report_acked
    when :owner_rejoin_prepare
      t[:stage]=:rejoin_permitted
    when :owner_rejoin_applied
      @acked_seq+=2;t[:stage]=:rejoin_acked
    end
  end
  def self.owner_stats_row
    aa=$game_party.battle_members.map{|a|row(a,true)};ee=$game_troop.members.map{|e|row(e,false)}
    ['T',aa.empty? ? '-' : aa.join('|'),ee.empty? ? '-' : ee.join('|')]
  end
  def self.roll_owner_escape(scene,t,meta)
    a=t[:actor];host=@join[:candidate][:actor]
    raise 'owner escape reservation unsafe' unless t[:peer]==owner_peer_snapshot && t[:owner]==snapshot_battler(a) &&
      t[:position]==owner_position && t[:bag]==BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag) && a.alive? && host.alive?
    t[:transition]=meta[:transition]
    before=BS2CoopGuestCharacter.capture(a,@owner)
    success=@owner_escape_preemptive || rand<@owner_escape_ratio
    Sound.play_escape if defined?(Sound) && Sound.respond_to?(:play_escape)
    a.escape_failed_state_turn_count if !success && a.respond_to?(:escape_failed_state_turn_count)
    a.escape_failed_reset_ap if a.respond_to?(:escape_failed_reset_ap)
    a.ap=0 if a.respond_to?(:ap=);a.clear_actions;a.on_battle_end if success
    @owner_escape_ratio+=0.1 unless success
    raise 'owner escape altered host/enemy/guest bag' unless t[:peer]==owner_peer_snapshot && t[:bag]==BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)
    t[:success]=success;t[:mutated]=true
    fields=['reverse_owner_escape_report',@lease_id,@join[:offer],@acked_seq,t[:transition],@owner,success ? 1 : 0,1]
    rows=[]
    if success
      part=owner_local_part(a,t[:bag]);c=part[:character]
      raise 'owner escape native HP/MP or identity changed' unless [:template,:class_id,:level,:exp,:hp,:mp,:equips].all?{|k|c[k]==before[k]} && a.alive?
      ids=$game_party.instance_variable_get(:@actors)
      raise 'owner escape live actor array changed' unless ids==[@owner,host.id]
      ids.delete(@owner)
      raise 'host-only actual roster not exact' unless $game_party.all_members.map{|v|v.id}==[host.id] && $game_party.battle_members.map{|v|v.id}==[host.id]
      BS2CoopGuestInventory.apply_party(@join[:candidate][:bag])
      @owner_departure={:actor=>a,:part=>part,:id=>t[:transition],:confirmed=>false,:restored=>false,:scene=>scene,
        :peer=>t[:peer],:origin=>@origin.dup,:start_position=>t[:position]}
      raise 'departed owner state or native peer changed' unless owner_saved_part_equal?(@owner_departure) && t[:peer]==owner_peer_snapshot
      fields+=BS2CoopGuestCharacter::FIELDS.map{|k|c[k]}+[part[:bag][:gold]]
      rows=settlement_rows(part)
    end
    rows<<owner_stats_row
    t[:stage]=:escape_report_pending
    log('REVERSE_OWNER_ESCAPE_NATIVE_ROLL',@lease_id,@join[:offer],t[:transition],success ? 1 : 0,$game_troop.object_id,
      $game_troop.members.map{|b|[b.object_id,b.hp,b.respond_to?(:ap) ? b.ap : 0].join(':')}.join(','))
    send_control(:owner_escape_report,fields,rows)
  rescue StandardError=>e
    join_fatal('owner native escape '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.owner_departed_lane_ready?
    return false unless owner_departed? && active? && !@disabled
    s=read_status;meta=read_owner_status;d=@owner_departure
    return false unless s && meta
    if s[:phase]=='held' || meta[:phase]=='held'
      join_fatal('owner departed server held');return false
    end
    return false unless owner_lane_identity?(s,meta) # bridge files may be one poll apart
    if s[:phase]!='owner_departed' || meta[:present] || meta[:departure]!=d[:id] || meta[:transition]!=0 || !owner_saved_part_equal?(d)
      join_fatal('owner departed lane/state changed');return false
    end
    !s[:paused]
  rescue StandardError=>e
    join_fatal('owner departed status '+e.class.to_s)
    false
  end
  def self.owner_position_emitted?(meta)
    path=File.join(IPC,'position.tsv')
    raw=File.open(path,'rb'){|fp|fp.read(129)}
    return false unless raw && raw.bytesize<=128
    fields=raw.strip.split("\t")
    return false unless fields.length==4 && fields[0,3].map{|v|v.to_i}==owner_position
    # Bridge publishes the accepted position sequence; a stable local tile
    # is also required, so a moving owner cannot rejoin on an old packet.
    return false if $game_player.moving? || $game_player.jumping?
    key=[owner_position,meta[:position_seq]]
    if @owner_position_gate!=key
      @owner_position_gate=key;@owner_position_at=Time.now
      return false
    end
    Time.now-@owner_position_at>=0.3
  rescue IOError,SystemCallError
    false
  end
  def self.begin_owner_rejoin(scene)
    return false unless owner_departed? && !@owner_transition && !@remote_input && !@remote_item_pending && !@escape && !@owner_departure[:terminal_escape] && !@disabled && owner_near_origin?
    return false if @owner_rejoin_retry_at && Time.now<@owner_rejoin_retry_at
    s=read_status;meta=read_owner_status;d=@owner_departure
    return false unless owner_lane_identity?(s,meta) && s[:phase]=='owner_departed' && !s[:paused] && meta[:outside] && meta[:departure]==d[:id] && owner_position_emitted?(meta)
    host=@join[:candidate][:actor]
    return false unless host.alive? && $game_party.battle_members.map{|a|a.id}==[host.id] && owner_saved_part_equal?(d)
    reasons=safe_boundary_reasons(scene).reject{|r|r=='owner_absent_or_dead'}
    return false unless reasons.empty?
    @owner_transition={:kind=>:rejoin,:stage=>:drain,:scene=>scene,:peer=>owner_peer_snapshot,:position=>owner_position,
      :position_seq=>meta[:position_seq],:actor=>d[:actor]}
    raise 'owner rejoin stats capture failed' unless capture_stats(:owner_rejoin_stats)
    log('REVERSE_OWNER_REJOIN_SAFE_BOUNDARY',@lease_id,@join[:offer],d[:id],meta[:position_seq],$game_troop.object_id,
      $game_troop.members.map{|b|[b.object_id,b.hp,b.respond_to?(:ap) ? b.ap : 0].join(':')}.join(','))
    true
  rescue StandardError=>e
    join_fatal('owner rejoin boundary '+e.class.to_s+' '+e.message.to_s[0,100]) if @owner_transition
    false
  end
  def self.apply_owner_rejoin(scene,t,meta)
    d=@owner_departure;host=@join[:candidate][:actor];a=d[:actor]
    raise 'owner rejoin exact permit or native peer changed' unless meta[:departure]==d[:id] && meta[:transition]>0 && t[:peer]==owner_peer_snapshot && t[:position]==owner_position && owner_saved_part_equal?(d)
    raise 'owner rejoin unsafe roster' unless $game_party.all_members.map{|v|v.id}==[host.id] && host.alive? && a.alive?
    t[:transition]=meta[:transition];t[:mutated]=true
    # Keep the host's actual battle bag separately; switch only to the owner's
    # unchanged personal bag on native rejoin. No battle setup/restart.
    @join[:candidate][:bag]=BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)
    BS2CoopGuestInventory.apply_party(d[:part][:bag])
    ids=$game_party.instance_variable_get(:@actors);ids.unshift(@owner)
    a.on_battle_start;a.clear_actions;a.make_start_ap(0) if a.respond_to?(:make_start_ap)
    expected=d[:part][:character];actual=BS2CoopGuestCharacter.capture(a,@owner)
    raise 'owner rejoin HP/MP/identity or peer changed' unless [:template,:class_id,:level,:exp,:hp,:mp,:equips].all?{|k|expected[k]==actual[k]} &&
      $game_party.battle_members.map{|v|v.id}==[@owner,host.id] && owner_peer_snapshot==t[:peer] && BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==d[:part][:bag]
    t[:stage]=:rejoin_apply_pending
    log('REVERSE_OWNER_REJOIN_NATIVE_APPLIED',@lease_id,@join[:offer],d[:id],t[:transition],a.object_id,$game_troop.object_id,
      $game_troop.members.map{|b|[b.object_id,b.hp,b.respond_to?(:ap) ? b.ap : 0].join(':')}.join(','))
    send_control(:owner_rejoin_applied,['reverse_owner_rejoin_applied',@lease_id,@join[:offer],@acked_seq,d[:id],t[:transition],@owner,1],[owner_stats_row])
  rescue StandardError=>e
    join_fatal('native owner rejoin '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.owner_transition_tick(scene)
    t=@owner_transition;return unless t && !@disabled
    pump
    return if @pending || !@queue.empty?
    s=read_status;meta=read_owner_status
    return join_fatal('owner transition server held') if s && meta && (s[:phase]=='held' || meta[:phase]=='held')
    return unless owner_lane_identity?(s,meta) && !s[:paused] && s[:seq]==@acked_seq
    case t[:stage]
    when :drain
      if t[:kind]==:escape
        return unless s[:phase]=='joined' && meta[:present] && meta[:transition]==0
        raise 'owner escape native state changed while draining' unless owner_peer_snapshot==t[:peer] && snapshot_battler(t[:actor])==t[:owner] && owner_position==t[:position]
        t[:stage]=:escape_intent_pending
        send_control(:owner_escape_intent,['reverse_owner_escape_intent',@lease_id,@join[:offer],@acked_seq,@owner,1,1,1])
      else
        d=@owner_departure
        return unless s[:phase]=='owner_departed' && !meta[:present] && meta[:outside] && meta[:departure]==d[:id] && meta[:position_seq]==t[:position_seq]
        raise 'owner rejoin native state changed while draining' unless owner_peer_snapshot==t[:peer] && owner_position==t[:position] && owner_saved_part_equal?(d)
        part=d[:part];t[:stage]=:rejoin_prepare_pending
        fields=['reverse_owner_rejoin_prepare',@lease_id,@join[:offer],@acked_seq,d[:id],@owner,1]+BS2CoopGuestCharacter::FIELDS.map{|k|part[:character][k]}+[part[:bag][:gold]]
        send_control(:owner_rejoin_prepare,fields,settlement_rows(part))
      end
    when :escape_reserved
      return unless s[:phase]=='owner_escape_reserved' && meta[:present] && meta[:kind]=='escape' && meta[:transition]>0
      roll_owner_escape(scene,t,meta)
    when :escape_report_acked
      return unless meta[:last]==t[:transition] && meta[:outcome]==(t[:success] ? 'escaped' : 'failed') && meta[:transition]==0
      if t[:success]
        d=@owner_departure
        return unless s[:phase]=='owner_departed' && !meta[:present] && meta[:departure]==d[:id]
        raise 'native owner escape peer changed before confirm' unless owner_peer_snapshot==t[:peer] && owner_saved_part_equal?(d)
        d[:confirmed]=true
        log('REVERSE_OWNER_ESCAPE_NATIVE_DEPARTED',@lease_id,@join[:offer],d[:id],@acked_seq,d[:actor].object_id,$game_troop.object_id,
          $game_troop.members.map{|b|[b.object_id,b.hp,b.respond_to?(:ap) ? b.ap : 0].join(':')}.join(','))
      else
        return unless s[:phase]=='joined' && meta[:present]
        raise 'owner failed escape peer changed' unless owner_peer_snapshot==t[:peer]
        raise 'owner failed escape overlay cleanup failed' unless BS2CoopReverseDepartedMap.cancel_prepare(scene)
        log('REVERSE_OWNER_ESCAPE_NATIVE_FAILED',@lease_id,@join[:offer],t[:transition],@acked_seq)
      end
      @owner_transition=nil
      scene.send(:turn_start)
    when :rejoin_permitted
      return unless s[:phase]=='owner_rejoin_permitted' && !meta[:present] && meta[:kind]=='rejoin' && meta[:transition]>0
      apply_owner_rejoin(scene,t,meta)
    when :rejoin_acked
      d=@owner_departure
      return unless s[:phase]=='joined' && meta[:present] && meta[:last]==t[:transition] && meta[:outcome]=='rejoined' && meta[:transition]==0
      raise 'confirmed owner rejoin peer changed' unless owner_peer_snapshot==t[:peer] && $game_party.battle_members.map{|a|a.id}==[@owner,@join[:candidate][:id]]
      d[:restored]=true
      raise 'native owner map overlay close failed' unless BS2CoopReverseDepartedMap.close(scene,true)
      log('REVERSE_OWNER_REJOIN_NATIVE_CONFIRMED',@lease_id,@join[:offer],d[:id],t[:transition],@acked_seq,d[:actor].object_id,$game_troop.object_id,
        $game_troop.members.map{|b|[b.object_id,b.hp,b.respond_to?(:ap) ? b.ap : 0].join(':')}.join(','))
      @owner_departure=nil;@owner_transition=nil;@owner_position_gate=nil;@owner_position_at=nil
      # Resume the same native deferred party selection / next scene frame.
      # No BattleManager.setup, no extra turn/AP reinitialization of the host.
    end
  rescue StandardError=>e
    join_fatal('owner transition '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.pre_native_host_only_victory
    return unless owner_departed? && action_live?
    d=@owner_departure;h=@join[:candidate][:actor]
    raise 'host-only actual victory proof unsafe' unless !@owner_transition && !@remote_input && $game_party.battle_members.map{|a|a.id}==[h.id] && h.alive? &&
      !$game_troop.members.empty? && $game_troop.members.all?{|e|e.hp==0} && owner_saved_part_equal?(d)
    d[:native_victory]=true;d[:final_troop]=$game_troop.object_id;d[:host_object]=h.object_id;d[:native_drop_rolls]=0
    log('REVERSE_HOST_ONLY_NATIVE_VICTORY_PRE',@lease_id,@join[:offer],d[:id],h.id,$game_troop.object_id)
  rescue StandardError=>e
    join_fatal('host-only native victory '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.host_only_reward(kind)
    d=@owner_departure
    raise 'host-only reward without actual victory' unless d && d[:native_victory]
    key=kind==:gold ? :host_gold_done : :host_drops_done
    raise 'duplicate host-only native reward' if d[key]
    d[:record_native_drops]=true if kind==:drops
    begin
      result=yield
      d[key]=true
      log('REVERSE_HOST_ONLY_NATIVE_REWARD',@lease_id,kind,$game_party.gold)
      result
    ensure
      d[:record_native_drops]=false
    end
  end
  def self.record_host_only_drop_roll
    d=@owner_departure
    d[:native_drop_rolls]+=1 if owner_departed? && d[:native_victory] && d[:record_native_drops]
  end
  def self.capture_host_only_pre_end
    d=@owner_departure;h=@join[:candidate][:actor]
    raise 'host-only pre-end native proof unsafe' unless d && d[:native_victory] && d[:host_gold_done] && d[:host_drops_done] && d[:native_drop_rolls]==1 &&
      $game_party.battle_members.map{|a|a.id}==[h.id] && h.alive? && h.object_id==d[:host_object] && $game_troop.object_id==d[:final_troop] && $game_troop.members.all?{|e|e.hp==0}
    raise 'host-only final native stats failed' unless capture_stats(:host_only_victory_stats)
    raise 'host-only native proof queue failed' unless enqueue(:host_only_victory_proof,['host_only_victory_proof',h.id,d[:id],@event,1])
    d[:proof_queued]=true
    log('REVERSE_HOST_ONLY_NATIVE_PROOF_CAPTURED',@lease_id,@join[:offer],d[:id],h.id,d[:native_drop_rolls])
  rescue StandardError=>e
    join_fatal('host-only native proof '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.prepare_host_only_victory
    d=@owner_departure;j=@join;h=j[:candidate][:actor];a=d[:actor]
    raise 'host-only actual native result missing' unless d[:proof_queued] && h.alive? && owner_saved_part_equal?(d) && $game_party.all_members.map{|v|v.id}==[h.id]
    d[:host_final]={:character=>BS2CoopGuestCharacter.capture(h,j[:candidate][:profile][:character][:template]),:bag=>BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)}
    ids=$game_party.instance_variable_get(:@actors);ids.unshift(@owner)
    BS2CoopGuestInventory.apply_party(d[:part][:bag]);rollback_clone(j)
    raise 'host-only owner native state not exact restored' unless $game_party.all_members.map{|v|v.id}==[@owner] && owner_local_part(a,BS2CoopGuestInventory.party_bag)==d[:part]
    d[:restored]=true
    raise 'host-only terminal overlay close failed' unless BS2CoopReverseDepartedMap.close(d[:scene],false)
    j[:stage]=:host_only_pending
    log('REVERSE_HOST_ONLY_NATIVE_RESULT_CAPTURED',@lease_id,j[:offer],d[:id],d[:host_final][:bag][:gold],d[:part][:bag][:gold],d[:native_drop_rolls])
  rescue StandardError=>e
    join_fatal('host-only native result '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.host_only_holding?
    owner_escape_enabled? && @join && @join[:stage]==:host_only_pending
  end
  def self.host_only_tick
    return unless @owner_departure && @join && !@disabled
    d=@owner_departure;j=@join;pump
    result=d[:terminal_result] || 0
    return unless @end_acked && !@pending && @queue.empty? && d[:proof_seq] && d[:proof_seq]+1==@acked_seq
    s=read_status;meta=read_owner_status
    return unless owner_lane_identity?(s,meta) && meta[:host_only] && meta[:departure]==d[:id] && meta[:proof]==d[:proof_seq]
    if result!=0
      term=read_owner_terminal_status
      return unless term && term[:result]==result && term[:seq]==@acked_seq && term[:phase]==s[:phase]
    end
    data=read_escrow_file('reverse-settlement.tsv','BS2REVSET1',j[:offer],512);return unless data
    h,rows=data;return unless rows.empty? && h.length==13 && h[5]==@acked_seq.to_s && h[6]==s[:phase]
    bag_rev=join_number(h[11],0,MAX_SEQ);char_rev=join_number(h[12],0,MAX_SEQ);revs=[bag_rev,char_rev]
    if d[:uncertain_tag]
      tag=d[:uncertain_tag];return unless meta[tag]
      d[tag]=true;d[:uncertain_tag]=nil
    end
    if s[:phase]=='committed'
      return unless meta[:host_only_finish] && meta[:host_only_owner_confirm] && d[:base_revs] && revs==d[:base_revs].map{|v|v+1}
      raise 'host-only departed owner local result changed' unless owner_local_part(d[:actor],BS2CoopGuestInventory.party_bag)==d[:part]
      @victory={:guest=>d[:part],:result=>result,:host_only=>true};j[:stage]=:settling
      return settlement_tick
    end
    return unless s[:phase]=='settlement_required' && !s[:paused]
    d[:base_revs] ||= revs
    raise 'host-only baseline revisions changed' unless d[:base_revs]==revs
    tag=if result==2
      !meta[:host_only_owner_confirm] ? :host_only_owner_confirm : nil
    else
      !meta[:host_only_finish] ? :host_only_finish : (!meta[:host_only_owner_confirm] ? :host_only_owner_confirm : nil)
    end
    return unless tag && !d[tag]
    part=tag==:host_only_finish ? d[:host_final] : d[:part]
    fields=['reverse_'+tag.to_s,@lease_id,j[:offer],@acked_seq,d[:proof_seq],d[:id],result,bag_rev,char_rev]+BS2CoopGuestCharacter::FIELDS.map{|k|part[:character][k]}+[part[:bag][:gold]]
    send_control(tag,fields,settlement_rows(part))
  rescue StandardError=>e
    join_fatal('host-only settlement '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.host_only_defeat_hold?
    owner_departed? && @owner_departure[:unsupported_defeat]
  end
  def self.hold_host_only_defeat
    return false unless owner_departed? && active?
    @owner_departure[:unsupported_defeat]=true
    capture_stats(:host_only_defeat_stats)
    log('REVERSE_HOST_ONLY_DEFEAT_HELD',@lease_id,@join[:offer],@owner_departure[:id])
    true
  end
end
if defined?(Scene_Battle)
  class Scene_Battle
    alias_method :bs2_reverse_owner_departed_frame,:update
    def update(*args,&block)
      if BS2CoopReverseOwner.owner_transition_holding?
        Scene_Base.instance_method(:update_basic).bind(self).call
        BS2CoopReverseOwner.owner_transition_tick(self)
        BS2CoopReverseDepartedMap.after_frame(self,false) if BS2CoopReverseOwner.owner_departed?
        return
      end
      if BS2CoopReverseOwner.owner_departed?
        allow=BS2CoopReverseOwner.owner_departed_lane_ready? && !BS2CoopReverseOwner.host_only_defeat_hold?
        unless allow && BS2CoopReverseDepartedMap.before_frame(self)
          Scene_Base.instance_method(:update_basic).bind(self).call
          BS2CoopReverseDepartedMap.after_frame(self,false)
          return
        end
        if BS2CoopReverseOwner.begin_owner_rejoin(self)
          Scene_Base.instance_method(:update_basic).bind(self).call
          BS2CoopReverseOwner.owner_transition_tick(self)
          BS2CoopReverseDepartedMap.after_frame(self,false) if BS2CoopReverseOwner.owner_departed?
          return
        end
        r=bs2_reverse_owner_departed_frame(*args,&block)
        if BS2CoopReverseOwner.owner_departed? && SceneManager.scene_is?(Scene_Battle)
          movement=!BS2CoopReverseOwner.owner_transition_holding? && BS2CoopReverseOwner.owner_departed_lane_ready? && !BS2CoopReverseOwner.host_only_defeat_hold?
          BS2CoopReverseDepartedMap.after_frame(self,movement)
        end
        return r
      end
      bs2_reverse_owner_departed_frame(*args,&block)
    end
    if method_defined?(:start_party_command_selection)
      alias_method :bs2_reverse_owner_rejoin_party,:start_party_command_selection
      def start_party_command_selection(*args,&block)
        if BS2CoopReverseOwner.owner_departed? && BS2CoopReverseOwner.begin_owner_rejoin(self)
          @bs2_reverse_deferred_party_selection=true
          return
        end
        r=bs2_reverse_owner_rejoin_party(*args,&block)
        # If the native engine opens a party command instead of directly
        # selecting its only living actor, take ONLY its original Fight
        # path. The native actor selection hook captures and closes remote
        # host input; the departed owner's local keys never choose an action.
        if BS2CoopReverseOwner.owner_departed? && @party_command_window && @party_command_window.active
          list=@party_command_window.instance_variable_get(:@list)
          index=list && list.index{|entry|entry[:symbol]==:fight && entry[:enabled]}
          unless index
            BS2CoopReverseOwner.departed_map_failed('native_party_fight_unavailable');return r
          end
          @party_command_window.select(index)
          unless @party_command_window.current_item_enabled? && @party_command_window.current_symbol==:fight
            BS2CoopReverseOwner.departed_map_failed('native_party_fight_invalid');return r
          end
          @party_command_window.send(:process_ok)
          BS2CoopReverseOwner.log('REVERSE_OWNER_DEPARTED_NATIVE_FIGHT_PATH')
        end
        r
      end
    end
  end
end
if defined?(BattleManager)
  class << BattleManager
    alias_method :bs2_reverse_host_only_native_victory,:process_victory
    def process_victory(*args,&block)
      BS2CoopReverseOwner.pre_native_host_only_victory
      bs2_reverse_host_only_native_victory(*args,&block)
    end
    alias_method :bs2_reverse_host_only_defeat,:process_defeat
    def process_defeat(*args,&block)
      if BS2CoopReverseOwner.owner_departed?
        if BS2CoopReverseOwner.host_only_terminal_enabled?
          return unless BS2CoopReverseOwner.pre_native_host_only_defeat
        else
          return if BS2CoopReverseOwner.hold_host_only_defeat
        end
      end
      bs2_reverse_host_only_defeat(*args,&block)
    end
  end
end
if defined?(Game_Troop) && Game_Troop.method_defined?(:make_drop_items)
  class Game_Troop
    alias_method :bs2_reverse_owner_native_drops,:make_drop_items
    def make_drop_items(*args,&block)
      BS2CoopReverseOwner.record_host_only_drop_roll
      bs2_reverse_owner_native_drops(*args,&block)
    end
  end
end

# Private exact clone bag boundary. The guest owner and all other actors
# retain original calls and inventory; no swap spans Scene_Battle updates.
class Game_Actor
  alias_method :bs2_reverse_item1_orig_usable,:usable?
  def usable?(item)
    return bs2_reverse_item1_orig_usable(item) unless item.is_a?(RPG::Item) && BS2CoopReverseOwner.private_item_actor?(self)
    return false unless BS2CoopReverseOwner.item_joined_lane? && BS2CoopReverseOwner.native_item1_definition?(item)
    begin
      BS2CoopReverseOwner.host_item_context(self){bs2_reverse_item1_orig_usable(item)}
    rescue StandardError
      false
    end
  end
  alias_method :bs2_reverse_item1_orig_use,:use_item
  def use_item(item)
    return bs2_reverse_item1_orig_use(item) unless item.is_a?(RPG::Item) && BS2CoopReverseOwner.private_item_actor?(self)
    raise "native remote item outside both joined lane" unless BS2CoopReverseOwner.item_joined_lane?
    BS2CoopReverseOwner.native_host_item_use(self,item){bs2_reverse_item1_orig_use(item)}
  end
end
if defined?(Game_Party) && Game_Party.method_defined?(:hzm_vxa_quickSkill_reset_use_count)
  class Game_Party
    alias_method :bs2_reverse_item1_orig_quick_reset,:hzm_vxa_quickSkill_reset_use_count
    def hzm_vxa_quickSkill_reset_use_count(*args,&block)
      result=bs2_reverse_item1_orig_quick_reset(*args,&block)
      BS2CoopReverseOwner.reset_host_quick_count(self)
      result
    end
  end
end

# Private reviewed host-only terminal parity. Slot2 remains native authority;
# only actual slot1 runs common11 after the host clone dies.
module BS2CoopReverseOwner
  def self.host_only_terminal_enabled?
    owner_escape_enabled? && ENV['BS2_REVERSE_OWNER_TERMINAL_PRIVATE']=='1'
  end
  def self.read_owner_terminal_status
    path=File.join(IPC,'reverse-owner-terminal.tsv')
    return nil if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f|f.read(513)}
    return nil unless raw && raw.bytesize<=512 && raw[-1,1]=="\n" && raw.ascii_only?
    a=raw.strip.split("\t",-1)
    return nil unless a.length==14 && a[0,4]==['BS2REVTERM1','online','2','1'] && @join && a[4]==@lease_id.to_s && a[5]==@join[:offer].to_s
    return nil unless [6,9,10,11,12].all?{|i|a[i]=~/\A[0-9]{1,16}\z/ && (0..MAX_SEQ).include?(a[i].to_i)} && ['-1','0','1','2'].include?(a[8]) && ['-1','0','1'].include?(a[13])
    {:seq=>a[6].to_i,:phase=>a[7],:result=>a[8].to_i,:pending=>a[9].to_i,:proof=>a[10].to_i,:input=>a[11].to_i,:departure=>a[12].to_i,:success=>a[13].to_i}
  rescue IOError,SystemCallError
    nil
  end
  def self.pre_native_host_only_defeat
    d=@owner_departure;j=@join;h=j[:candidate][:actor]
    raise 'host-only actual native defeat unsafe' unless host_only_terminal_enabled? && action_live? && owner_departed? && !@owner_transition && !@remote_input && !@remote_item_pending && !d[:terminal_escape] && !d[:terminal_result] &&
      $game_party.battle_members.map{|a|a.id}==[h.id] && h.hp==0 && h.dead? && $game_troop.members.any?{|e|e.hp>0} && owner_saved_part_equal?(d) && reviewed_encounter?(@map,@event,@troop)
    action_after(@action_in_flight) if @action_in_flight
    raise 'host-only defeat HP0 stats capture failed' unless capture_stats(:host_only_defeat_stats)
    raise 'host-only defeat proof queue failed' unless enqueue(:host_only_defeat_proof,['host_only_defeat_proof',h.id,d[:id],@event,1])
    d[:terminal_result]=2;d[:proof_queued]=true;d[:final_troop]=$game_troop.object_id;d[:host_object]=h.object_id;d[:terminal_position]=owner_position
    log('REVERSE_HOST_ONLY_NATIVE_DEFEAT_PROOF_CAPTURED',@lease_id,j[:offer],d[:id],h.id,h.hp,d[:final_troop])
    true
  rescue StandardError=>e
    join_fatal('host-only native defeat proof '+e.class.to_s+' '+e.message.to_s[0,100]);false
  end
  def self.host_only_escape_protocol_tick(scene,r,s)
    d=@owner_departure;j=@join
    return unless host_only_terminal_enabled? && d && r && escape_status_identity?(s) && s[:phase]=='owner_departed' && !s[:paused] && s[:offer]==j[:offer] && s[:host]==r[:actor].id
    pump
    return if @pending || !@queue.empty?
    term=read_owner_terminal_status
    return unless term && term[:phase]==s[:phase] && term[:seq]==s[:seq] && s[:seq]==@acked_seq
    t=d[:terminal_escape]
    if !t
      return unless term[:pending]==r[:id] && term[:result]==-1 && r[:stage]==:accepted && r[:choice]==[:escape,-1]
      validate_remote(r)
      a=r[:actor];enemy=owner_peer_snapshot[:enemies];bag=BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag);hp=a.hp;mp=a.mp
      raise 'host-only escape unsafe native roster' unless $game_party.battle_members.map{|v|v.id}==[a.id] && !scene.instance_variable_get(:@subject).equal?(a) && owner_saved_part_equal?(d)
      success=@host_escape_preemptive || rand<@host_escape_ratio
      Sound.play_escape if defined?(Sound) && Sound.respond_to?(:play_escape)
      a.escape_failed_state_turn_count if !success && a.respond_to?(:escape_failed_state_turn_count)
      a.escape_failed_reset_ap if a.respond_to?(:escape_failed_reset_ap)
      a.ap=0 if a.respond_to?(:ap=);a.clear_actions
      @host_escape_ratio+=0.1 unless success
      raise 'host-only escape altered owner, enemy or bag' unless owner_saved_part_equal?(d) && owner_peer_snapshot[:enemies]==enemy && BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==bag && a.hp==hp && a.mp==mp
      d[:terminal_escape]={:stage=>:report_pending,:seq=>@acked_seq,:input=>r[:id],:actor=>a,:success=>success,:enemy=>enemy,:bag=>bag,:hp=>hp,:mp=>mp,:troop=>$game_troop.object_id}
      enemies=$game_troop.members.map{|b|row(b,false)}
      log('REVERSE_HOST_ONLY_NATIVE_ESCAPE_ROLL',@lease_id,j[:offer],d[:id],r[:id],a.id,success ? 1 : 0,$game_troop.object_id,$game_troop.members.map{|b|[b.object_id,b.hp,b.respond_to?(:ap) ? b.ap : 0].join(':')}.join(','))
      raise 'host-only escape report not sent' unless send_control(:host_only_escape_report,['reverse_host_only_escape_report',@lease_id,j[:offer],@acked_seq,r[:id],a.id,d[:id],success ? 1 : 0,1,success ? 1 : 0],[['T',row(a,true),enemies.join('|')]])
      return
    end
    return unless t[:stage]==:report_acked && @acked_seq==t[:seq]+1 && term[:pending]==0 && term[:proof]==@acked_seq && term[:input]==t[:input] && term[:departure]==d[:id] && term[:success]==(t[:success] ? 1 : 0)
    a=t[:actor]
    raise 'host-only escape proof altered actual battle' unless $game_troop.object_id==t[:troop] && owner_peer_snapshot[:enemies]==t[:enemy] && owner_saved_part_equal?(d) && a.hp==t[:hp] && a.mp==t[:mp] && BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==t[:bag]
    @remote_input=nil
    if t[:success]
      d[:terminal_result]=1;d[:proof_seq]=@acked_seq;d[:proof_queued]=true;d[:terminal_position]=owner_position
      d[:final_troop]=$game_troop.object_id;d[:host_object]=a.object_id
      log('REVERSE_HOST_ONLY_NATIVE_ESCAPE_ABORT_SELECTED',@lease_id,j[:offer],d[:id],t[:input],@acked_seq)
      BattleManager.send(:process_abort)
    else
      d[:terminal_escape]=nil
      log('REVERSE_HOST_ONLY_NATIVE_ESCAPE_FAILED',@lease_id,j[:offer],d[:id],t[:input],@acked_seq,$game_troop.object_id,$game_troop.members.map{|b|[b.object_id,b.hp,b.respond_to?(:ap) ? b.ap : 0].join(':')}.join(','))
      scene.send(:turn_start)
    end
  rescue StandardError=>e
    join_fatal('host-only native escape '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.prepare_host_only_nonvictory(result)
    d=@owner_departure;j=@join;h=j[:candidate][:actor];a=d[:actor]
    raise 'host-only native nonvictory not proven' unless host_only_terminal_enabled? && d[:terminal_result]==result && d[:proof_queued] && d[:final_troop]==$game_troop.object_id && d[:host_object]==h.object_id && owner_saved_part_equal?(d) && $game_party.all_members.map{|v|v.id}==[h.id] && owner_position==d[:terminal_position] && !d[:host_gold_done] && !d[:host_drops_done] && !$game_self_switches[[@map,@event,'D']]
    if result==1
      raise 'host-only escape native result not living' unless h.alive? && d[:terminal_escape] && d[:terminal_escape][:success]
      d[:host_final]={:character=>BS2CoopGuestCharacter.capture(h,j[:candidate][:profile][:character][:template]),:bag=>BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)}
      raise 'host-only escape native result awarded inventory' unless d[:host_final][:bag]==d[:terminal_escape][:bag]
    end
    ids=$game_party.instance_variable_get(:@actors);ids.unshift(@owner)
    BS2CoopGuestInventory.apply_party(d[:part][:bag]);rollback_clone(j)
    raise 'host-only owner native state not exact restored' unless $game_party.all_members.map{|v|v.id}==[@owner] && owner_local_part(a,BS2CoopGuestInventory.party_bag)==d[:part]
    d[:restored]=true
    raise 'host-only terminal overlay close failed' unless BS2CoopReverseDepartedMap.close(d[:scene],false)
    j[:stage]=:host_only_pending
    log('REVERSE_HOST_ONLY_NATIVE_NONVICTORY_RESTORED',@lease_id,j[:offer],d[:id],result,d[:part][:bag][:gold],*d[:terminal_position])
  rescue StandardError=>e
    join_fatal('host-only native nonvictory '+e.class.to_s+' '+e.message.to_s[0,100])
  end
  def self.host_only_local_nonvictory_equal?
    d=@owner_departure
    d && d[:restored] && d[:terminal_position]==owner_position && owner_local_part(d[:actor],BS2CoopGuestInventory.party_bag)==d[:part] && !$game_self_switches[[@map,@event,'D']]
  end
end
end
