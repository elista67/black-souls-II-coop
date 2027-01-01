# encoding: UTF-8
# Experimental guest-owned battle: host clone, action and settlement adapter.
if ENV['BS2_REVERSE_JOIN_PRIVATE']=='1'
module BS2CoopReverseHostJoin
  ROOT=File.expand_path(File.dirname(__FILE__))
  @local=nil;@retry_at=0;@escaped_lease=nil
  def self.busy?;!!@local;end
  def self.log(*v);File.open(File.join(ROOT,'reverse-host-join.log'),'ab'){|f|f.puts(v.join(' '))};rescue StandardError;nil;end
  def self.host_actor
    return nil unless $game_party && !$game_party.in_battle
    ids=$game_party.all_members.reject{|a|a.id==BS2CoopGuestSlot.guest_id}
    ids.length==1 && ids[0].alive? ? ids[0] : nil
  end
  def self.fidelity(actor)
    return nil unless actor && actor.alive? && actor.states.empty?
    [:state_turns,:state_steps,:state_frames,:buff_turns,:actions,:skill_seal].each do |field|
      v=actor.instance_variable_get(('@'+field.to_s).to_sym)
      return nil unless v.nil? || (v.respond_to?(:empty?) && v.empty?)
    end
    partners=actor.instance_variable_get(:@partners)
    parent=actor.instance_variable_get(:@parent_id)
    return nil unless partners.nil? || (partners.is_a?(Array) && partners.compact.empty?)
    return nil unless parent.nil? || parent==0
    return nil if actor.respond_to?(:spirit?) && actor.spirit?
    return nil if actor.respond_to?(:chanting?) && actor.chanting?
    return nil unless [actor.hp,actor.mp,actor.tp].all?{|v|v.is_a?(Numeric) && v==v.to_i}
    buffs=actor.instance_variable_get(:@buffs);params=actor.instance_variable_get(:@param_plus)
    learned=actor.instance_variable_get(:@skills)
    return nil unless buffs.is_a?(Array) && buffs.length==8 && buffs.all?{|v|v==0} && params.is_a?(Array) && params.length==8 && params.all?{|v|v==0} && learned.is_a?(Array)
    return nil unless learned.all?{|id|id.is_a?(Integer) && $data_skills[id]}
    skills=actor.skills.map{|skill|skill.id}.sort.uniq;learned=learned.sort.uniq
    return nil unless skills.length<=128 && learned.length<=128 && (learned-skills).empty?
    {:params=>(0..7).map{|i|actor.param(i).to_i},:skills=>skills,:learned=>learned,:attack=>actor.attack_skill_id,:guard=>actor.guard_skill_id,:clean=>true}
  rescue StandardError;nil;end
  def self.reconstructable?(actor,char,f)
    # Check that the ordinary typed state really describes this host actor.
    # A disposable clone stays off-party and strictly local.
    data=$game_actors.instance_variable_get(:@data)
    return false unless data.is_a?(Array)
    old_size=data.length;old_db=$data_actors.length;id=[old_size,old_db].max
    return false unless id>0 && id<=999999 && !$data_actors[id]
    base=$data_actors[actor.id];return false unless base
    copy=Marshal.load(Marshal.dump(base));copy.id=id;copy.class_id=char[:class_id];copy.initial_level=char[:level]
    $data_actors[id]=copy
    clone=$game_actors[id]
    return false unless clone && BS2CoopGuestCharacter.bind_template_slots(clone,char[:template]) && BS2CoopGuestCharacter.apply(clone,char)
    clone.instance_variable_set(:@skills,f[:learned].dup)
    clone.instance_variable_set(:@voice_id,char[:template])
    BS2CoopGuestCharacter.capture(clone,char[:template])==char && fidelity(clone)==f
  rescue StandardError=>e;log('REVERSE_HOST_FIDELITY_ERROR',e.class,e.message);false
  ensure
    if defined?(id) && id && defined?(old_db) && old_db && $data_actors && $data_actors.length>old_db
      $data_actors[id]=nil
      $data_actors.pop while $data_actors.length>old_db && $data_actors[-1].nil?
    end
    if defined?(data) && data.is_a?(Array) && defined?(id) && id && defined?(old_size) && old_size
      data[id]=nil if id<data.length
      data.pop while data.length>old_size && data[-1].nil?
    end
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
  def self.reviewed_multi_enemy_data?(map,event,troop)
    expected=multi_enemy_roster(map,event,troop);return true unless expected
    db=$data_troops[troop]
    db && db.members.map{|m|[m.enemy_id,m.hidden]}==expected.map{|id|[id,false]} &&
      reviewed_tier1_single_troop?(db,troop) && reviewed_tier2_troop?(db,troop) && reviewed_t8_troop?(db,troop) && BS2CoopSolo.original_event?(map,event,troop)
  end
  def self.safe_offer?(s)
    return false unless s && s[:phase]=='watching' && !s[:paused] && s[:lease]>0 && s[:seq]>0 && s[:origin][0]==$game_map.map_id
    return false unless ($game_player.x-s[:origin][1]).abs+($game_player.y-s[:origin][2]).abs<=5
    return false if $game_player.moving? || $game_player.jumping?
    # Let the existing map position bridge publish the new tile first; the
    # server still independently revalidates the authoritative radius.
    pos=File.join(BS2CoopReverseWire::IPC,'position.tsv')
    return false unless File.file?(pos)
    return false if Time.now-File.mtime(pos)<0.3
    row=File.open(pos,'rb'){|f|f.read(128)}.to_s.strip.split("\t")
    return false unless row.length==4 && row[0,3]==[$game_map.map_id,$game_player.x,$game_player.y].map{|v|v.to_s}
    return false unless BS2Progress.safe_map? && !$game_party.in_battle && !BS2CoopHostDeath.busy?
    return false if BS2CoopHostAttack.instance_variable_get(:@active) || BS2CoopHostAttack.instance_variable_get(:@pending)
    queue=BS2CoopHostAttack.instance_variable_get(:@queue)
    return false unless queue.is_a?(Array) && queue.empty?
    event=BS2CoopEventInteraction.state;return false if event && event[:intent]
    # A configured checkpoint directory requires a fresh writer-idle proof.
    return false if BS2CoopCheckpoint.directory && !BS2CoopCheckpoint.writer_idle?
    solo=BS2CoopSolo.state
    solo && solo[:role]==1 && solo[:phase]=='active' && solo[:id]==s[:lease] && solo[:kind]=='encounter' &&
      reviewed_encounter?(s[:origin][0],s[:event],s[:troop]) &&
      [solo[:map],solo[:event],solo[:troop]]==[s[:origin][0],s[:event],s[:troop]] &&
      reviewed_multi_enemy_data?(s[:origin][0],s[:event],s[:troop])
  end
  def self.offer_rows(char,f)
    kinds={:none=>'N',:weapon=>'W',:armor=>'A'}
    rows=char[:equips].map{|i,k,v|['C',i,kinds[k],v]}
    rows<<(['P']+f[:params]);rows<<(['S']+f[:skills]);rows<<(['L']+f[:learned]);rows<<['F',f[:attack],f[:guard],1]
    rows
  end
  def self.begin_offer(s)
    return unless ENV['BS2_REVERSE_JOIN_PRIVATE']=='1'
    # A successful escape must not immediately rejoin the same battle.
    # Moving outside the original radius then returning re-enables it.
    if @escaped_lease && s
      outside=s[:origin][0]!=$game_map.map_id || ($game_player.x-s[:origin][1]).abs+($game_player.y-s[:origin][2]).abs>5
      if s[:lease]!=@escaped_lease || outside;@escaped_lease=nil;else;return;end
    end
    return if Time.now.to_f<@retry_at || !safe_offer?(s)
    actor=host_actor;return unless actor
    char=BS2CoopGuestCharacter.capture(actor,actor.id);f=fidelity(actor)
    unless f && reconstructable?(actor,char,f)
      @retry_at=Time.now.to_f+5;log('REVERSE_HOST_UNSUPPORTED_CHARACTER');return
    end
    bag=BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)
    progress=BS2Progress.read_state;return unless progress && progress[:role]==1
    args=[s[:lease],s[:seq],progress[:revision],1,1]+[:template,:class_id,:level,:exp,:hp,:mp,:tp].map{|k|char[k]}
    req=BS2CoopReverseWire.send_command('reverse_offer',args,offer_rows(char,f))
    return unless req
    @local={:lease=>s[:lease],:offer=>nil,:expected_offer=>s[:last_offer]+1,:actor=>actor,:char=>char,:fidelity=>f,:bag=>bag,:map=>$game_map.map_id,:x=>$game_player.x,:y=>$game_player.y,:req=>req,:stage=>'offer'}
    log('REVERSE_HOST_OFFER',s[:lease],s[:seq])
  rescue StandardError=>e;log('REVERSE_HOST_OFFER_ERROR',e.class,e.message);end
  def self.baseline_equal?
    p=@local;a=host_actor
    p && a && a.equal?(p[:actor]) && $game_map.map_id==p[:map] && $game_player.x==p[:x] && $game_player.y==p[:y] &&
      BS2CoopGuestCharacter.capture(a,a.id)==p[:char] && fidelity(a)==p[:fidelity] && BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==p[:bag]
  end
  def self.tick
    BS2CoopReverseWire.receipt
    BS2CoopReverseWire.reconcile_item_choice
    s=BS2CoopReverseWire.status
    return begin_offer(s) unless @local
    p=@local
    receipt=BS2CoopReverseWire.last_receipt
    if p[:stage]=='offer' && !p[:offer] && s && baseline_equal?
      terminal=['watching','ended','unavailable','escape_retired'].include?(s[:phase])
      rejected=receipt && receipt[:id]==p[:req] && receipt[:outcome]=='rejected'
      cancelled=s[:lease]==p[:lease] && s[:last_offer]==p[:expected_offer] && ['denied','cancelled','expired','ended','disconnected'].include?(s[:outcome])
      # No bag was sent, so a different lease cannot have joined our actor.
      if terminal && (rejected || cancelled || s[:lease]!=p[:lease])
        BS2CoopReverseWire.reconcile_prepermit(p)
        @local=nil;@retry_at=Time.now.to_f+5;log('REVERSE_HOST_OFFER_REJECTED');return
      end
    end
    if ENV['BS2_REVERSE_PARITY_PRIVATE']=='1' && s && (s[:phase]=='escape_committed' || p[:escape_imported])
      escape_tick(s)
      return
    end
    if ENV['BS2_REVERSE_OWNER_TERMINAL_PRIVATE']=='1' && s
      owner=BS2CoopReverseWire.owner_status(s);terminal=BS2CoopReverseWire.owner_terminal(s)
      if p[:host_only_terminal] || (owner && terminal && owner[:host_only] && [1,2].include?(terminal[:result]))
        return unless owner && terminal && !owner[:present] && owner[:host_only] && owner[:departure]>0 && owner[:proof]>0 && owner[:proof]<s[:seq] && [1,2].include?(terminal[:result])
        proof={:departure=>owner[:departure],:proof=>owner[:proof],:result=>terminal[:result]}
        return if p[:host_only_terminal] && p[:host_only_terminal]!=proof
        p[:host_only_terminal]=proof
        if proof[:result]==2
          death_tick(s,{:settlement_result=>2,:defeat_proof=>proof[:proof]})
        else
          terminal_escape_tick(s,proof)
        end
        return
      end
    end
    if ENV['BS2_REVERSE_PARTIAL_PRIVATE']=='1' && s
      partial=BS2CoopReverseWire.partial(s)
      if p[:partial_before] || (partial && partial[:dead_slot]==1)
        partial_tick(s,partial)
        return
      end
    end
    if ENV['BS2_REVERSE_PARITY_PRIVATE']=='1' && ENV['BS2_REVERSE_DEATH_PRIVATE']=='1' && s
      parity=BS2CoopReverseWire.parity(s)
      if p[:death_before] || (parity && parity[:settlement_result]==2)
        death_tick(s,parity)
        return
      end
    end
    return unless s && s[:lease]==p[:lease]
    if p[:offer] && s[:last_offer]==p[:offer] && ['denied','cancelled','expired','ended','disconnected'].include?(s[:outcome]) && ['watching','ended','unavailable','escape_retired'].include?(s[:phase]) && baseline_equal?
      BS2CoopReverseWire.reconcile_prepermit(p)
      @local=nil;@retry_at=Time.now.to_f+5;log('REVERSE_HOST_OFFER_RELEASED',s[:outcome]);return
    end
    if s[:phase]=='offered' && p[:stage]=='offer' && s[:offer]>0 && !BS2CoopReverseWire.pending? && baseline_equal?
      p[:offer]=s[:offer]
      rows=[];{:item=>'I',:weapon=>'W',:armor=>'A'}.each{|k,code|p[:bag][k].keys.sort.each{|i|n=p[:bag][k][i];rows<<['B',code,i,n] if n>0}}
      req=BS2CoopReverseWire.send_command('reverse_offer_bag',[p[:lease],p[:offer],p[:bag][:gold]],rows)
      if req;p[:req]=req;p[:stage]='bag';log('REVERSE_HOST_ESCROW_SENT',p[:lease],p[:offer]);end
    end
    if ['permitted','joined','held','settlement_required','committed','retired'].include?(s[:phase]) && p[:offer]==s[:offer]
      p[:stage]=s[:phase]
      settlement_tick(s) if ['committed','retired'].include?(s[:phase])
    end
  rescue StandardError=>e;log('REVERSE_HOST_TICK_ERROR',e.class,e.message);end
  def self.terminal_escape_matches?(actor,clone,h,g,parts)
    actor && clone && BS2Progress.local_value(parts)==false &&
      BS2CoopGuestCharacter.capture(actor,actor.id)==h[:char] && BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==h[:bag] &&
      BS2CoopGuestCharacter.export==g[:char] && BS2CoopGuestInventory.export==g[:bag]
  end
  def self.terminal_escape_tick(s,proof)
    p=@local
    return unless p && s[:lease]==p[:lease] && s[:offer]==p[:offer] && !$game_party.in_battle && BS2Progress.safe_map? && !BS2CoopReversePreview.active?
    return unless ['committed','retired'].include?(s[:phase])
    set=BS2CoopReverseWire.settlement(s);return unless set && set[:seq]==s[:seq] && set[:host_staged] && set[:guest_staged] && BS2CoopReverseWire.same_status?(s)
    key=[set[:lease],set[:offer],set[:seq],set[:bag_rev],set[:char_rev]]
    map=s[:origin][0];event=s[:event];parts=[map,event,'D'];flag="ss.#{map}.#{event}.D"
    return unless map==$game_map.map_id && BS2Progress::RULES[flag]==parts && BS2Progress.local_value(parts)==false
    progress=BS2Progress.read_state;return unless progress && progress[:role]==1 && progress[:values][flag]!=true
    actor=host_actor;clone=$game_actors[BS2CoopGuestSlot.guest_id];return unless actor && clone
    if s[:phase]=='retired'
      expected=p[:terminal_escape_expected]
      if expected && p[:terminal_escape_imported]==key && set[:host_ack] && set[:guest_ack] && terminal_escape_matches?(actor,clone,expected[0],expected[1],parts)
        BS2CoopReverseWire.reconcile_ack(key,true)
        @local=nil;log('REVERSE_HOST_ONLY_ESCAPE_SETTLED',key.join(','),actor.hp,$game_party.gold)
      end
      return
    end
    h=BS2CoopReverseWire.result_settlement(set,1,1);g=BS2CoopReverseWire.result_settlement(set,2,1)
    return unless h && g && BS2CoopReverseWire.same_status?(s)
    current=reviewed_current_bag(s,p);return unless current
    return unless [:template,:class_id,:level,:exp,:equips].all?{|k|h[:char][k]==p[:char][k]} && h[:bag][:gold]<=current[:gold] &&
      [:item,:weapon,:armor].all?{|k|h[:bag][k].all?{|id,n|n<=current[k].fetch(id,0)}}
    if !p[:terminal_escape_imported]
      return unless baseline_equal?
      old_guest_bag=BS2CoopGuestInventory.export;original=Marshal.dump(DataManager.make_save_contents)
      begin
        BS2CoopGuestInventory.apply_party(h[:bag])
        raise 'host-only escape result import failed' unless BS2CoopGuestCharacter.apply(actor,h[:char])
        raise 'escaped owner bag import failed' unless BS2CoopGuestInventory.import_checkpoint(g[:bag])
        ok=BS2CoopGuestInventory.with_bag{BS2CoopGuestCharacter.apply(clone,g[:char])}
        raise 'escaped owner result import failed' unless ok && terminal_escape_matches?(actor,clone,h,g,parts)
        p[:terminal_escape_imported]=key;p[:terminal_escape_expected]=[h,g]
        log('REVERSE_HOST_ONLY_ESCAPE_IMPORTED',key.join(','),actor.hp,h[:bag][:gold],clone.hp,g[:bag][:gold])
      rescue StandardError=>e
        DataManager.extract_save_contents(Marshal.load(original))
        BS2CoopGuestInventory.import_checkpoint(old_guest_bag) if old_guest_bag
        p[:actor]=$game_party.leader
        SceneManager.goto(Scene_Map);log('REVERSE_HOST_ONLY_ESCAPE_IMPORT_ERROR',e.class,e.message);return
      end
    end
    return unless p[:terminal_escape_imported]==key && p[:terminal_escape_expected]==[h,g] && terminal_escape_matches?(actor,clone,h,g,parts)
    BS2CoopReverseWire.reconcile_ended_choice(set[:lease],set[:offer],proof[:proof])
    BS2CoopReverseWire.reconcile_ack(key,set[:host_ack])
    return if set[:host_ack] || BS2CoopReverseWire.pending?
    BS2CoopReverseWire.send_command('reverse_settle_ack',key)
  rescue StandardError=>e;log('REVERSE_HOST_ONLY_ESCAPE_ERROR',e.class,e.message);end
  def self.escape_matches?(actor,p,part)
    actor && part && $game_map.map_id==p[:map] && $game_player.x==p[:x] && $game_player.y==p[:y] &&
      BS2CoopGuestCharacter.capture(actor,actor.id)==part[:char] && BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==part[:bag] &&
      BS2Progress.local_value(p[:escape_flag])==p[:escape_local_d] &&
      BS2CoopGuestCharacter.export==p[:escape_guest_char] && BS2CoopGuestInventory.export==p[:escape_guest_bag]
  end
  def self.escape_tick(s)
    p=@local
    return unless p && !$game_party.in_battle && BS2Progress.safe_map? && !BS2CoopReversePreview.active?
    parity=BS2CoopReverseWire.parity(s);return unless parity
    actor=host_actor;return unless actor
    if p[:escape_imported] && parity[:last_escape]==p[:escape_imported] && escape_matches?(actor,p,p[:escape_expected])
      BS2CoopReverseWire.reconcile_ack(p[:escape_imported],true,'reverse_escape_ack')
      @escaped_lease=p[:lease];@local=nil;log('REVERSE_HOST_ESCAPE_SETTLED',parity[:last_escape].join(','));return
    end
    return unless s[:phase]=='escape_committed' && s[:lease]==p[:lease] && s[:offer]==p[:offer]
    key=parity[:escape_result];return unless key && key[0,2]==[p[:lease],p[:offer]]
    h=BS2CoopReverseWire.escape_result(key);return unless h && BS2CoopReverseWire.same_status?(s)
    return unless [:template,:class_id,:level,:exp,:equips].all?{|k|h[:char][k]==p[:char][k]}
    return unless h[:bag][:gold]<=p[:bag][:gold] && [:item,:weapon,:armor].all?{|k| h[:bag][k].all?{|id,n|n<=p[:bag][k].fetch(id,0)}}
    if !p[:escape_imported]
      return unless baseline_equal?
      map=s[:origin][0];event=s[:event];parts=[map,event,'D'];flag="ss.#{map}.#{event}.D"
      return unless map==$game_map.map_id && BS2Progress::RULES[flag]==parts && BS2Progress.local_value(parts)==false
      p[:escape_flag]=parts;p[:escape_local_d]=false
      p[:escape_guest_char]=BS2CoopGuestCharacter.export;p[:escape_guest_bag]=BS2CoopGuestInventory.export
      original=Marshal.dump(DataManager.make_save_contents)
      begin
        BS2CoopGuestInventory.apply_party(h[:bag])
        raise 'host escape result import failed' unless BS2CoopGuestCharacter.apply(actor,h[:char]) && escape_matches?(actor,p,h)
        p[:escape_imported]=key;p[:escape_expected]=h
        log('REVERSE_HOST_ESCAPE_IMPORTED',key.join(','),actor.hp,h[:bag][:gold])
      rescue StandardError=>e
        DataManager.extract_save_contents(Marshal.load(original))
        BS2CoopGuestInventory.import_checkpoint(p[:escape_guest_bag]) if p[:escape_guest_bag]
        p[:actor]=$game_party.leader
        SceneManager.goto(Scene_Map);log('REVERSE_HOST_ESCAPE_IMPORT_ERROR',e.class,e.message);return
      end
    end
    return unless p[:escape_imported]==key && p[:escape_expected]==h && escape_matches?(actor,p,h)
    BS2CoopReverseWire.reconcile_escape_choice(key)
    BS2CoopReverseWire.reconcile_ack(key,false,'reverse_escape_ack')
    return if BS2CoopReverseWire.pending?
    BS2CoopReverseWire.send_command('reverse_escape_ack',key)
  rescue StandardError=>e;log('REVERSE_HOST_ESCAPE_SETTLEMENT_ERROR',e.class,e.message);end
  # The actual host native common event runs only after a fresh server
  # all-dead proof; while it runs, input/save/ordinary network guards stay active.
  def self.death_running_raw?
    @local && @local[:death_running]
  end
  def self.native_death_update_failed(error)
    p=@local
    return unless p && p[:death_running]
    p[:partial_before] ? partial_fail(p,error) : death_fail(p,error)
  end
  def self.death_native_running?
    @local && @local[:death_running] && !BS2Progress.safe_map?
  end
  # A dead host receives the native intermediate victory result once, then
  # runs its own common11. No remote bonfire or inventory is copied.
  def self.partial_flags_equal?(p)
    p[:partial_flags] && p[:partial_flags].all?{|k,v|BS2Progress.local_value(k)==v}
  end
  def self.partial_fail(p,error)
    log('REVERSE_HOST_PARTIAL_HELD',error.class,error.message)
    if p[:partial_committed_seen]
      p[:death_running]=false
      return
    end
    snapshot=p[:partial_after_reward] || p[:partial_before]
    DataManager.extract_save_contents(Marshal.load(snapshot)) if snapshot
    BS2CoopGuestInventory.import_checkpoint(p[:partial_guest_bag]) if p[:partial_guest_bag]
    p[:actor]=$game_party.leader
    p[:death_running]=false;p[:partial_failed]=true
    SceneManager.goto(Scene_Map)
  rescue StandardError=>e
    p[:death_running]=false;p[:partial_failed]=true
    log('REVERSE_HOST_PARTIAL_ROLLBACK_ERROR',e.class,e.message)
  end
  def self.partial_tick(s,meta)
    p=@local
    return unless p && meta && meta[:dead_slot]==1 && meta[:dead_actor]==s[:host_actor] && !p[:partial_failed] &&
      s[:lease]==p[:lease] && s[:offer]==p[:offer] && !$game_party.in_battle && !BS2CoopReversePreview.active? && BS2Progress.safe_map?
    return unless meta[:seq]==s[:seq] && meta[:host_reward] && meta[:guest_reward] && BS2CoopReverseWire.same_status?(s)
    map=s[:origin][0];event=s[:event];parts=[map,event,'D'];flag="ss.#{map}.#{event}.D"
    return unless reviewed_encounter?(map,event,s[:troop]) && BS2Progress::RULES[flag]==parts
    actor=host_actor;clone=$game_actors[BS2CoopGuestSlot.guest_id]
    raise 'native partial death actor identity missing' if p[:death_running] && !(actor && clone)
    return unless actor && clone
    progress=BS2Progress.read_state;return unless progress && progress[:role]==1
    p[:partial_committed_seen]=true if ['committed','retired'].include?(s[:phase])
    return unless (p[:partial_committed_seen] ? progress[:values][flag]==true : progress[:values][flag]!=true)
    if !p[:partial_before]
      return unless s[:phase]=='settlement_required' && !meta[:death_staged] && baseline_equal? && map==$game_map.map_id &&
        BS2CoopSolo.original_event?(map,event,s[:troop]) && BS2Progress.local_value(parts)==false
      intermediate=BS2CoopReverseWire.partial_reward(meta)
      return unless intermediate && intermediate[:char][:hp]==1 && [:template,:class_id,:equips].all?{|k|intermediate[:char][k]==p[:char][k]} &&
        intermediate[:char][:exp]>=p[:char][:exp] && intermediate[:bag][:gold]>=p[:bag][:gold] && BS2CoopReverseWire.same_status?(s)
      common=$data_common_events[11];return unless common && common.list
      p[:partial_before]=Marshal.dump(DataManager.make_save_contents)
      p[:partial_guest_char]=BS2CoopGuestCharacter.export;p[:partial_guest_bag]=BS2CoopGuestInventory.export
      raise 'guest state unavailable' unless p[:partial_guest_char] && p[:partial_guest_bag]
      BS2CoopGuestInventory.apply_party(intermediate[:bag])
      raise 'native intermediate host reward import failed' unless BS2CoopGuestCharacter.apply(actor,intermediate[:char]) && death_capture(actor)==intermediate &&
        BS2CoopGuestCharacter.export==p[:partial_guest_char] && BS2CoopGuestInventory.export==p[:partial_guest_bag]
      BS2Progress.set_local(parts,true)
      raise 'native intermediate D flag unavailable' unless BS2Progress.local_value(parts)==true
      p[:partial_intermediate]=intermediate
      p[:partial_flags]=BS2Progress::RULES.values.map{|k|[k,BS2Progress.local_value(k)]}
      p[:partial_after_reward]=Marshal.dump(DataManager.make_save_contents)
      p[:partial_bonfire_vars]=[29,30,31].map{|i|$game_variables[i]}
      p[:death_running]=true
      $game_party.remove_actor(BS2CoopGuestSlot.guest_id)
      $game_map.interpreter.setup(common.list,0)
      log('REVERSE_HOST_PARTIAL_NATIVE_START',map,event,intermediate[:bag][:gold],actor.hp)
      return
    end
    if p[:death_running]
      final=death_capture(actor)
      raise 'unsupported native host partial death result' unless death_result_allowed?(p[:partial_intermediate],final)
      $game_party.add_actor(BS2CoopGuestSlot.guest_id) unless $game_party.all_members.any?{|a|a.id==BS2CoopGuestSlot.guest_id}
      raise 'guest state changed in native host partial death' unless BS2CoopGuestCharacter.export==p[:partial_guest_char] && BS2CoopGuestInventory.export==p[:partial_guest_bag]
      p[:partial_flags].each{|k,v|BS2Progress.set_local(k,v) if BS2Progress.local_value(k)!=v}
      raise 'shared flags changed in native host partial death' unless partial_flags_equal?(p)
      p[:death_running]=false;p[:partial_final]=final;p[:partial_map]=[$game_map.map_id,$game_player.x,$game_player.y,$game_player.direction]
      log('REVERSE_HOST_PARTIAL_NATIVE_DONE',map,p[:partial_map][0],actor.hp,final[:bag][:gold],p[:partial_map][1,3].join(','))
    end
    return unless p[:partial_final] && death_capture(actor)==p[:partial_final] && [$game_map.map_id,$game_player.x,$game_player.y,$game_player.direction]==p[:partial_map] && partial_flags_equal?(p)
    if s[:phase]=='settlement_required'
      BS2CoopReverseWire.reconcile_ended_choice(meta[:lease],meta[:offer],meta[:proof])
      receipt=BS2CoopReverseWire.last_receipt
      if p[:partial_req] && receipt && receipt[:id]==p[:partial_req] && receipt[:outcome]=='rejected' && !meta[:death_staged]
        raise 'native host partial death settlement rejected'
      end
      if meta[:death_staged]
        BS2CoopReverseWire.reconcile_partial_stage(p[:partial_stage_key],true) if p[:partial_stage_key]
        return
      end
      if p[:partial_req]
        return unless p[:partial_stage_time] && Time.now-p[:partial_stage_time]>3 && p[:partial_stage_key] &&
          BS2CoopReverseWire.reconcile_partial_stage(p[:partial_stage_key])
        p[:partial_req]=nil
      end
      return if BS2CoopReverseWire.pending?
      h=p[:partial_final];c=h[:char];b=h[:bag]
      key=[meta[:lease],meta[:offer],meta[:seq],meta[:proof],0,meta[:bag_rev],meta[:char_rev]]
      kinds={:none=>'N',:weapon=>'W',:armor=>'A'}
      rows=c[:equips].map{|i,k,v|['C',i,kinds[k],v]}
      {:item=>'I',:weapon=>'W',:armor=>'A'}.each{|k,code|b[k].keys.sort.each{|id|rows<<['B',code,id,b[k][id]]}}
      args=key+[:template,:class_id,:level,:exp,:hp,:mp,:tp].map{|k|c[k]}+[b[:gold],1,11]
      req=BS2CoopReverseWire.send_command('reverse_partial_death_finish',args,rows)
      if req;p[:partial_req]=req;p[:partial_stage_key]=key;p[:partial_stage_time]=Time.now;log('REVERSE_HOST_PARTIAL_STAGED',key.join(','));end
      return
    end
    return unless ['committed','retired'].include?(s[:phase]) && meta[:death_staged]
    set=BS2CoopReverseWire.settlement(s);return unless set && set[:seq]==s[:seq] && set[:host_staged] && set[:guest_staged] && BS2CoopReverseWire.same_status?(s)
    key=[set[:lease],set[:offer],set[:seq],set[:bag_rev],set[:char_rev]]
    if s[:phase]=='retired'
      expected=p[:partial_committed]
      if expected && p[:partial_imported]==key && set[:host_ack] && set[:guest_ack] && BS2CoopGuestCharacter.export==expected[:char] && BS2CoopGuestInventory.export==expected[:bag]
        BS2CoopReverseWire.reconcile_ack(key,true)
        @local=nil;log('REVERSE_HOST_PARTIAL_SETTLED',key.join(','),$game_map.map_id,actor.hp,$game_party.gold)
      end
      return
    end
    h=BS2CoopReverseWire.result_settlement(set,1,0);g=BS2CoopReverseWire.result_settlement(set,2,0)
    return unless h && g && h==p[:partial_final] && BS2CoopReverseWire.same_status?(s)
    if !p[:partial_imported]
      before_guest=BS2CoopGuestCharacter.export;before_bag=BS2CoopGuestInventory.export
      begin
        raise 'guest survivor bag import failed' unless BS2CoopGuestInventory.import_checkpoint(g[:bag])
        ok=BS2CoopGuestInventory.with_bag{BS2CoopGuestCharacter.apply(clone,g[:char])}
        raise 'guest survivor result import failed' unless ok && BS2CoopGuestCharacter.export==g[:char] && BS2CoopGuestInventory.export==g[:bag] && death_capture(actor)==h
        p[:partial_imported]=key;p[:partial_committed]=g
      rescue StandardError=>e
        restored_bag=BS2CoopGuestInventory.import_checkpoint(before_bag)
        restored_char=BS2CoopGuestInventory.with_bag{BS2CoopGuestCharacter.apply(clone,before_guest)}
        unless restored_bag && restored_char && BS2CoopGuestCharacter.export==before_guest && BS2CoopGuestInventory.export==before_bag
          p[:partial_failed]=true;log('REVERSE_HOST_PARTIAL_MIRROR_ROLLBACK_HELD')
        end
        log('REVERSE_HOST_PARTIAL_MIRROR_IMPORT_ERROR',e.class,e.message);return
      end
    end
    return unless p[:partial_imported]==key && p[:partial_committed]==g && BS2CoopGuestCharacter.export==g[:char] && BS2CoopGuestInventory.export==g[:bag]
    BS2CoopReverseWire.reconcile_partial_stage(p[:partial_stage_key],true) if p[:partial_stage_key]
    BS2CoopReverseWire.reconcile_ack(key,set[:host_ack])
    return if set[:host_ack] || BS2CoopReverseWire.pending?
    BS2CoopReverseWire.send_command('reverse_settle_ack',key)
  rescue StandardError=>e
    partial_fail(p,e) if p
  end
  def self.reviewed_current_bag(s,p)
    return p[:bag] unless ENV['BS2_REVERSE_ITEM1_PRIVATE']=='1'
    current=BS2CoopReverseWire.current_bag(s);ledger=BS2CoopReverseWire.item_status(s)
    return nil unless current && ledger && ledger[:revision]==current[:revision] && ledger[:pending]==0 && BS2CoopReverseWire.same_status?(s)
    expected=BS2CoopGuestInventory.copy_bag(p[:bag])
    qty=expected[:item].fetch(1,0);return nil if current[:revision]>qty
    remaining=qty-current[:revision]
    if remaining>0;expected[:item][1]=remaining;else;expected[:item].delete(1);end
    current[:bag]==expected ? current[:bag] : nil
  end
  def self.death_result_allowed?(p,part)
    c=part[:char];b=part[:bag];old=p[:char];base=p[:bag]
    return false unless c && b && c[:hp]>0 && [:template,:class_id,:level,:exp,:equips].all?{|k|c[k]==old[k]} && b[:gold]<=base[:gold]
    [:item,:weapon,:armor].all? do |kind|
      b[kind].all? do |id,n|
        was=base[kind].fetch(id,0)
        n<=was || (kind==:item && ([1,2].include?(id) && n<=99 || id==17 && n<=99 && n<=was+1))
      end
    end
  end
  def self.death_capture(actor)
    {:char=>BS2CoopGuestCharacter.capture(actor,actor.id),:bag=>BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)}
  end
  def self.death_flags_equal?(p)
    p[:death_flags] && p[:death_flags].all?{|parts,v|BS2Progress.local_value(parts)==v}
  end
  def self.death_fail(p,error)
    log('REVERSE_HOST_DEATH_HELD',error.class,error.message)
    snapshot=p[:death_before] || p[:death_original]
    if snapshot
      DataManager.extract_save_contents(Marshal.load(snapshot))
      BS2CoopGuestInventory.import_checkpoint(p[:death_guest_bag]) if p[:death_guest_bag]
      p[:actor]=$game_party.leader
    end
    p[:death_running]=false;p[:death_failed]=true
    SceneManager.goto(Scene_Map)
  rescue StandardError=>e
    p[:death_running]=false;p[:death_failed]=true
    log('REVERSE_HOST_DEATH_ROLLBACK_ERROR',e.class,e.message)
  end
  def self.death_tick(s,parity)
    p=@local
    return unless p && parity && parity[:settlement_result]==2 && !p[:death_failed] && !$game_party.in_battle && !BS2CoopReversePreview.active? && BS2Progress.safe_map?
    return unless s[:lease]==p[:lease] && s[:offer]==p[:offer] && parity[:defeat_proof]>0 && parity[:defeat_proof]<s[:seq]
    set=BS2CoopReverseWire.settlement(s);return unless set && set[:seq]==s[:seq] && BS2CoopReverseWire.same_status?(s)
    map=s[:origin][0];event=s[:event];parts=[map,event,'D'];flag="ss.#{map}.#{event}.D"
    return unless reviewed_encounter?(map,event,s[:troop]) && BS2Progress::RULES[flag]==parts
    progress=BS2Progress.read_state
    return unless progress && progress[:role]==1 && progress[:values][flag]!=true
    actor=host_actor;clone=$game_actors[BS2CoopGuestSlot.guest_id]
    raise 'native death recovery identity missing' if p[:death_running] && !(actor && clone)
    return unless actor && clone
    p[:death_committed_seen]=true if ['committed','retired'].include?(s[:phase])
    if !p[:death_before]
      return unless s[:phase]=='settlement_required' && !set[:host_staged] && baseline_equal? && map==$game_map.map_id &&
        BS2CoopSolo.original_event?(map,event,s[:troop]) && BS2Progress.local_value(parts)==false
      common=$data_common_events[11]
      return unless common && common.list
      current=reviewed_current_bag(s,p);return unless current
      p[:death_original]=Marshal.dump(DataManager.make_save_contents)
      p[:death_guest_char]=BS2CoopGuestCharacter.export;p[:death_guest_bag]=BS2CoopGuestInventory.export
      BS2CoopGuestInventory.apply_party(current)
      raise 'current host item ledger import failed' unless BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==current
      p[:death_baseline_bag]=current
      log('REVERSE_HOST_DEATH_ITEM_LEDGER_IMPORTED',current[:item].fetch(1,0)) if ENV['BS2_REVERSE_ITEM1_PRIVATE']=='1'
      p[:death_before]=Marshal.dump(DataManager.make_save_contents)
      raise 'guest state unavailable' unless p[:death_guest_char] && p[:death_guest_bag]
      p[:death_flags]=BS2Progress::RULES.values.map{|k|[k,BS2Progress.local_value(k)]}
      p[:death_running]=true
      $game_party.remove_actor(BS2CoopGuestSlot.guest_id)
      actor.hp=1
      $game_map.interpreter.setup(common.list,0)
      log('REVERSE_HOST_DEATH_NATIVE_START',map,event,p[:bag][:gold])
      return
    end
    if p[:death_running]
      # First safe map after the original interpreter and any native transfer.
      result=death_capture(actor)
      raise 'unsupported native host death result' unless death_result_allowed?({:char=>p[:char],:bag=>p[:death_baseline_bag]||p[:bag]},result)
      $game_party.add_actor(BS2CoopGuestSlot.guest_id) unless $game_party.all_members.any?{|a|a.id==BS2CoopGuestSlot.guest_id}
      raise 'guest state changed in native host death' unless BS2CoopGuestCharacter.export==p[:death_guest_char] && BS2CoopGuestInventory.export==p[:death_guest_bag]
      p[:death_flags].each{|k,v|BS2Progress.set_local(k,v) if BS2Progress.local_value(k)!=v}
      raise 'shared flags changed in native host death' unless death_flags_equal?(p)
      p[:death_running]=false;p[:death_result]=result;p[:death_map]=[$game_map.map_id,$game_player.x,$game_player.y,$game_player.direction]
      log('REVERSE_HOST_DEATH_NATIVE_DONE',map,p[:death_map][0],actor.hp,result[:bag][:gold],p[:death_map][1,3].join(','))
    end
    return unless p[:death_result] && death_capture(actor)==p[:death_result] && [$game_map.map_id,$game_player.x,$game_player.y,$game_player.direction]==p[:death_map] && death_flags_equal?(p)
    if s[:phase]=='settlement_required'
      BS2CoopReverseWire.reconcile_ended_choice(set[:lease],set[:offer],parity[:defeat_proof])
      receipt=BS2CoopReverseWire.last_receipt
      if p[:death_stage_req] && receipt && receipt[:id]==p[:death_stage_req] && receipt[:outcome]=='rejected' && !set[:host_staged]
        raise 'native host death settlement rejected'
      end
      if set[:host_staged]
        BS2CoopReverseWire.reconcile_death_stage(p[:death_stage_key],p[:death_stage_kind]||'reverse_settle_host') if p[:death_stage_key]
        return
      end
      if p[:death_stage_req]
        return unless p[:death_stage_time] && Time.now-p[:death_stage_time]>3 &&
          p[:death_stage_key] && BS2CoopReverseWire.retry_death_stage(p[:death_stage_key],p[:death_stage_kind]||'reverse_settle_host')
        p[:death_stage_req]=nil
      end
      return if BS2CoopReverseWire.pending?
      h=p[:death_result];c=h[:char];b=h[:bag]
      if p[:host_only_terminal]
        q=p[:host_only_terminal]
        key=[set[:lease],set[:offer],set[:seq],q[:proof],q[:departure],2,set[:bag_rev],set[:char_rev]]
        kind='reverse_host_only_finish'
      else
        key=[set[:lease],set[:offer],set[:seq],2,set[:bag_rev],set[:char_rev]]
        kind='reverse_settle_host'
      end
      kinds={:none=>'N',:weapon=>'W',:armor=>'A'}
      rows=c[:equips].map{|i,k,v|['C',i,kinds[k],v]}
      {:item=>'I',:weapon=>'W',:armor=>'A'}.each{|k,code|b[k].keys.sort.each{|id|rows<<['B',code,id,b[k][id]]}}
      args=key+[:template,:class_id,:level,:exp,:hp,:mp,:tp].map{|k|c[k]}+[b[:gold],1,11]
      req=BS2CoopReverseWire.send_command(kind,args,rows)
      if req;p[:death_stage_req]=req;p[:death_stage_key]=key;p[:death_stage_kind]=kind;p[:death_stage_time]=Time.now;log('REVERSE_HOST_DEATH_STAGED',key.join(','));end
      return
    end
    return unless ['committed','retired'].include?(s[:phase]) && set[:host_staged] && set[:guest_staged]
    key=[set[:lease],set[:offer],set[:seq],set[:bag_rev],set[:char_rev]]
    if s[:phase]=='retired'
      expected=p[:death_committed]
      if expected && p[:death_imported]==key && set[:host_ack] && set[:guest_ack] && BS2CoopGuestCharacter.export==expected[:char] && BS2CoopGuestInventory.export==expected[:bag]
        BS2CoopReverseWire.reconcile_ack(key,true)
        @local=nil;log('REVERSE_HOST_DEATH_SETTLED',key.join(','),$game_map.map_id,actor.hp,$game_party.gold)
      end
      return
    end
    h=BS2CoopReverseWire.result_settlement(set,1,2);g=BS2CoopReverseWire.result_settlement(set,2,2)
    return unless h && g && h==p[:death_result] && BS2CoopReverseWire.same_status?(s)
    if !p[:death_imported]
      before_guest=BS2CoopGuestCharacter.export;before_bag=BS2CoopGuestInventory.export
      begin
        raise 'guest death bag import failed' unless BS2CoopGuestInventory.import_checkpoint(g[:bag])
        ok=BS2CoopGuestInventory.with_bag{BS2CoopGuestCharacter.apply(clone,g[:char])}
        raise 'guest death result import failed' unless ok && BS2CoopGuestCharacter.export==g[:char] && BS2CoopGuestInventory.export==g[:bag] && death_capture(actor)==h
        p[:death_imported]=key;p[:death_committed]=g
      rescue StandardError=>e
        restored_bag=BS2CoopGuestInventory.import_checkpoint(before_bag)
        restored_char=BS2CoopGuestInventory.with_bag{BS2CoopGuestCharacter.apply(clone,before_guest)}
        unless restored_bag && restored_char && BS2CoopGuestCharacter.export==before_guest && BS2CoopGuestInventory.export==before_bag
          p[:death_failed]=true;log('REVERSE_HOST_DEATH_MIRROR_ROLLBACK_HELD')
        end
        log('REVERSE_HOST_DEATH_MIRROR_IMPORT_ERROR',e.class,e.message);return
      end
    end
    return unless p[:death_imported]==key && p[:death_committed]==g && BS2CoopGuestCharacter.export==g[:char] && BS2CoopGuestInventory.export==g[:bag]
    BS2CoopReverseWire.reconcile_death_stage(p[:death_stage_key],p[:death_stage_kind]||'reverse_settle_host') if p[:death_stage_key]
    BS2CoopReverseWire.reconcile_ack(key,set[:host_ack])
    return if set[:host_ack] || BS2CoopReverseWire.pending?
    BS2CoopReverseWire.send_command('reverse_settle_ack',key)
  rescue StandardError=>e
    if p && p[:death_committed_seen]
      p[:death_running]=false;log('REVERSE_HOST_DEATH_COMMITTED_HELD',e.class,e.message)
    elsif p
      death_fail(p,e)
    end
  end
  def self.result_matches?(actor,clone,h,g,parts)
    actor && clone && BS2Progress.local_value(parts)==true &&
      BS2CoopGuestCharacter.capture(actor,actor.id)==h[:char] && BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==h[:bag] &&
      BS2CoopGuestCharacter.export==g[:char] && BS2CoopGuestInventory.export==g[:bag]
  end
  def self.settlement_tick(s)
    p=@local
    return unless p && !$game_party.in_battle && BS2Progress.safe_map? && !BS2CoopReversePreview.active?
    set=BS2CoopReverseWire.settlement(s);return unless set
    key=[set[:lease],set[:offer],set[:seq],set[:bag_rev],set[:char_rev]]
    return unless set[:seq]==s[:seq] && set[:host_staged] && set[:guest_staged] && BS2CoopReverseWire.same_status?(s)
    map=s[:origin][0];event=s[:event];parts=[map,event,'D'];flag="ss.#{map}.#{event}.D"
    return unless map==$game_map.map_id && BS2Progress::RULES[flag]==parts && BS2CoopSolo::EVENTS[[map,event]] && BS2CoopSolo::EVENTS[[map,event]].include?(s[:troop])
    progress=BS2Progress.read_state
    return unless progress && progress[:role]==1 && progress[:values][flag]==true
    actor=host_actor;clone=$game_actors[BS2CoopGuestSlot.guest_id]
    return unless actor && clone
    if s[:phase]=='retired'
      expected=p[:result_expected]
      if p[:imported]==key && expected && set[:host_ack] && set[:guest_ack] && set[:phase]=='retired' &&
          result_matches?(actor,clone,expected[0],expected[1],parts)
        BS2CoopReverseWire.reconcile_ack(key,true)
        @local=nil;log('REVERSE_HOST_SETTLED',key.join(','),flag)
      end
      return
    end
    return unless s[:phase]=='committed' && set[:phase]=='committed'
    h=BS2CoopReverseWire.result_settlement(set,1);g=BS2CoopReverseWire.result_settlement(set,2)
    return unless h && g && BS2CoopReverseWire.same_status?(s)
    if !p[:imported]
      return unless baseline_equal?
      return unless [:template,:class_id,:equips].all?{|k|h[:char][k]==p[:char][k]}
      old_guest_bag=BS2CoopGuestInventory.export
      original=Marshal.dump(DataManager.make_save_contents)
      begin
        BS2CoopGuestInventory.apply_party(h[:bag])
        raise 'host result import failed' unless BS2CoopGuestCharacter.apply(actor,h[:char])
        raise 'guest result bag import failed' unless BS2CoopGuestInventory.import_checkpoint(g[:bag])
        ok=BS2CoopGuestInventory.with_bag{BS2CoopGuestCharacter.apply(clone,g[:char])}
        raise 'guest result character import failed' unless ok
        BS2Progress.set_local(parts,true)
        raise 'imported result mismatch' unless result_matches?(actor,clone,h,g,parts)
        p[:imported]=key;p[:result_expected]=[h,g]
        log('REVERSE_HOST_IMPORTED',key.join(','),actor.hp,h[:bag][:gold],clone.hp,g[:bag][:gold],flag)
      rescue StandardError=>e
        DataManager.extract_save_contents(Marshal.load(original))
        BS2CoopGuestInventory.import_checkpoint(old_guest_bag) if old_guest_bag
        p[:actor]=$game_party.leader
        SceneManager.goto(Scene_Map);log('REVERSE_HOST_IMPORT_ERROR',e.class,e.message);return
      end
    end
    return unless p[:imported]==key && p[:result_expected]==[h,g] && result_matches?(actor,clone,h,g,parts)
    BS2CoopReverseWire.reconcile_ack(key,set[:host_ack])
    return if set[:host_ack] || BS2CoopReverseWire.pending?
    BS2CoopReverseWire.send_command('reverse_settle_ack',key)
  rescue StandardError=>e;log('REVERSE_HOST_SETTLEMENT_ERROR',e.class,e.message);end
  def self.preview_ready?(lease,offer)
    s=BS2CoopReverseWire.status;p=@local
    s && p && s[:phase]=='joined' && s[:lease]==lease && s[:offer]==offer && p[:lease]==lease && p[:offer]==offer && baseline_equal?
  end
end
if defined?(Scene_Map)
  class Scene_Map
    alias_method :bs2_reverse_host_join_map,:update
    def update(*args,&block)
      BS2CoopReverseHostJoin.tick
      if BS2CoopReverseHostJoin.busy? && !BS2CoopReversePreview.active? && !BS2CoopReverseHostJoin.death_native_running?
        # Keep display/input/network pump alive, but freeze the actual map
        # and inventory until escrow is denied, settled or safely released.
        update_basic
        return
      end
      native_recovery=BS2CoopReverseHostJoin.death_running_raw?
      begin
        bs2_reverse_host_join_map(*args,&block)
      rescue StandardError=>e
        raise unless native_recovery
        BS2CoopReverseHostJoin.native_death_update_failed(e)
      end
    end
  end
end
end
