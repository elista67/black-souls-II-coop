# encoding: UTF-8
# Experimental exclusive native guest battle. No second damage simulation.
module BS2CoopSolo
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  EVENTS={[29,24]=>[177],[37,8]=>[65,66,67,68,69,70],[37,31]=>[65,66,67,68,69,70],[37,32]=>[65,66,67,68,69,70],[37,33]=>[65,66,67,68,69,70],[37,34]=>[65,66,67,68,69,70],[37,35]=>[65,66,67,68,69,70],[37,36]=>[65,66,67,68,69,70],[37,38]=>[65,66,67,68,69,70],[37,39]=>[65,66,67,68,69,70],[37,40]=>[65,66,67,68,69,70],[37,42]=>[65,66,67,68,69,70],[37,43]=>[65,66,67,68,69,70],[37,44]=>[65,66,67,68,69,70],[37,45]=>[65,66,67,68,69,70],[37,46]=>[65,66,67,68,69,70],[37,48]=>[65,66,67,68,69,70],[37,49]=>[65,66,67,68,69,70],[37,50]=>[65,66,67,68,69,70],[37,51]=>[65,66,67,68,69,70],[37,52]=>[65,66,67,68,69,70],[47,7]=>[129],[51,13]=>[1],[51,14]=>[1],[51,15]=>[3],[51,16]=>[4],[53,15]=>[8],[53,16]=>[8],[53,17]=>[8],[53,19]=>[4],[53,20]=>[8],[53,21]=>[8]}
  EVENTS[[37,BS2BuildProfile.tier_event_id]]=EVENTS.delete([37,8]) if BS2BuildProfile.full?
  @local=nil;@counter=0;@host_response=nil;@host_applied=nil;@running=false
  def self.log(*v);File.open(File.join(ROOT,'solo.log'),'ab'){|f|f.puts(v.join(' '))};rescue StandardError;nil;end
  def self.state
    path=File.join(IPC,'solo-status.tsv');return nil if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f|f.read(513)};return nil unless raw.bytesize<=512 && raw[-1,1]=="\n"
    a=raw.strip.split("\t")
    legacy=a.length==14 && a[0]=='BS2SOLO1'
    death=a.length==17 && a[0]=='BS2SOLO2' && a[14]=='death' && a[15]=~/\A[0-9]{1,16}\z/ && a[15].to_i>0 && ['0','1'].include?(a[16])
    return nil unless (legacy || death) && a[1]=='online' && ['1','2'].include?(a[2]) && ['idle','requested','active','finished'].include?(a[3])
    return nil if death && (a[3]=='requested' || a[5,3]!=['0','0','0'])
    return nil unless a[4..9].all?{|v|v=~/\A[0-9]{1,16}\z/} && a[10]=~/\A(?:-1|0|1|2)\z/ && a[11]=~/\A[0-9]{1,16}\z/ && a[13]=~/\A(?:-1|0|1|2)\z/
    @last_state={:role=>a[2].to_i,:phase=>a[3],:id=>a[4].to_i,:map=>a[5].to_i,:event=>a[6].to_i,:troop=>a[7].to_i,:bag_rev=>a[8].to_i,:char_rev=>a[9].to_i,:result=>a[10].to_i,:last_id=>a[11].to_i,:outcome=>a[12],:tier=>a[13].to_i,
      :kind=>death ? 'death' : 'encounter',:battle_seq=>death ? a[15].to_i : 0,:host_applied=>death && a[16]=='1'}
  rescue IOError,SystemCallError;nil;end
  def self.locked?;s=state;s && s[:phase]!='idle';end
  def self.host_locked?;s=state || @last_state;!!@shared_host_end || (s && s[:role]==1 && s[:phase]!='idle');end
  def self.host_combat_locked?;s=state || @last_state;s && s[:role]==1 && ['active','finished'].include?(s[:phase]);end
  def self.owns_flag?(parts)
    s=state || @last_state;s && s[:kind]!='death' && s[:phase]!='idle' && parts==[s[:map],s[:event],'D']
  end
  def self.guest_busy?;!!@local;end
  def self.command(kind,args,rows=[])
    @counter+=1;req='S'+Time.now.to_i.to_s+rand(1000000).to_s+@counter.to_s
    File.open(File.join(IPC,'solo-command.tsv'),'wb'){|f|f.puts(([req,kind]+args).join("\t"));rows.each{|row|f.puts(row.join("\t"))}}
    log('SOLO_SEND',kind,req);req
  rescue IOError,SystemCallError;nil;end
  def self.rejected?(req)
    return false unless req
    raw=File.open(File.join(IPC,'solo-receipt.tsv'),'rb'){|f|f.read(513)};a=raw.strip.split("\t",3)
    return false unless raw[-1,1]=="\n" && a[0]==req && a[1]=='rejected'
    log('SOLO_REJECTED',a[2]);true
  rescue IOError,SystemCallError;false;end
  def self.simple_page?(list,troop)
    return false unless list
    if troop==177
      return false unless list.map{|c|c.code}==[117,355,301,601,123,0,602,123,0,603,117,0,604,0] && list[1].parameters==['reset_stealth']
      list=list[0,1]+list[2..-1]
    end
    return false unless list.map{|c|c.code}==[117,301,601,123,0,602,123,0,603,117,0,604,0]
    list[0].parameters==[49] && list[1].parameters==[0,troop,true,true] && list[3].parameters==['D',0] && list[6].parameters==['B',0] && list[9].parameters==[11]
  end
  def self.host_tier
    return 2 if $game_switches[14]
    $game_variables[38].to_i>=1 ? 1 : 0
  end
  # Review the exact random-branch command structure, not arbitrary event scripts.
  def self.random_page_tier(page)
    return nil unless page && page.trigger==2
    c=page.condition
    return nil if [c.switch2_valid,c.self_switch_valid,c.item_valid,c.actor_valid].any?
    tier= if !c.switch1_valid && c.variable_valid && c.variable_id==38 && c.variable_value==1;1
          elsif c.switch1_valid && c.switch1_id==14 && !c.variable_valid;2
          end
    return nil unless tier
    list=page.list;prefix=tier==1 ? [117,122] : [122]
    block=[111,301,601,123,0,602,123,0,603,117,0,604,0,412]
    return nil unless list.map{|cmd|cmd.code}==prefix+block*3+[0]
    return nil unless (tier!=1 || list[0].parameters==[49]) && list[prefix.length-1].parameters==[4,4,0,2,1,3]
    troops=tier==1 ? [65,66,67] : [68,69,70]
    troops.each_with_index do |tr,i|
      a=list[prefix.length+i*block.length,block.length]
      return nil unless a[0].parameters==[1,4,0,i+1,0] && a[1].parameters==[0,tr,true,true] && a[3].parameters==['D',0] && a[6].parameters==['B',0] && a[9].parameters==[11]
    end
    tier
  end
  def self.reviewed_full_origin?(source,id)
    return false unless BS2BuildProfile.full? && id==37 && source && source.id==37 && [source.x,source.y]==[1,9] && source.pages.length==4
    pages=source.pages
    return false unless random_page_tier(pages[0])==1 && random_page_tier(pages[1])==2 &&
      pages[0,2].all?{|page|page.priority_type==1 && page.move_type==3 && !page.through}
    pages[0,2].each_with_index do |page,i|
      prefix=i==0 ? 2 : 1
      indents=[0]*prefix+[0,1,1,2,2,1,2,2,1,2,2,1,1,0]*3+[0]
      return false unless page.list.map{|cmd|cmd.indent}==indents &&
        page.list.select{|cmd|[0,601,602,603,604,412].include?(cmd.code)}.all?{|cmd|cmd.parameters.empty?}
    end
    [2,3].each do |i|
      page=pages[i];c=page.condition;ch=(i==2 ? 'B' : 'D')
      return false unless page.trigger==4 && page.priority_type==1 && page.move_type==0 && page.through && c.self_switch_valid && c.self_switch_ch==ch &&
        ![c.switch1_valid,c.switch2_valid,c.variable_valid,c.item_valid,c.actor_valid].any? &&
        page.list.map{|cmd|[cmd.code,cmd.indent]}==[205,505,505,505,123,0].map{|code|[code,0]} &&
        page.list[0].parameters.length==2 && page.list[0].parameters[0]==0 && page.list[4].parameters==[ch,1] && page.list[5].parameters.empty?
      route=page.list[0].parameters[1]
      rows=i==2 ? [[42,[128]],[15,[240]],[42,[255]],[0,[]]] : [[42,[0]],[15,[600]],[42,[255]],[0,[]]]
      return false unless !route.repeat && !route.skippable && route.wait &&
        route.list.map{|cmd|[cmd.code,cmd.parameters]}==rows &&
        page.list[1,3].map{|cmd|cmd.parameters.length==1 ? [cmd.parameters[0].code,cmd.parameters[0].parameters] : nil}==rows[0,3]
    end
    true
  rescue StandardError
    false
  end
  def self.reviewed_full_active_tier(event,id)
    source=event.instance_variable_get(:@event);page=event.instance_variable_get(:@page)
    return nil unless reviewed_full_origin?(source,id)
    tier=random_page_tier(page)
    return nil unless tier && page.equal?(source.pages[tier-1]) && event.instance_variable_get(:@list).equal?(page.list)
    tier
  rescue StandardError
    nil
  end
  def self.page_troops(event,map,id)
    allowed=EVENTS[[map,id]];return [] unless event && allowed
    if map==37
      tier=if BS2BuildProfile.full? && id==BS2BuildProfile.tier_event_id
        reviewed_full_active_tier(event,id)
      else
        random_page_tier(event.instance_variable_get(:@page))
      end
      return [] unless tier
      return tier==1 ? allowed[0,3] : allowed[3,3]
    end
    simple_page?(event.instance_variable_get(:@list),allowed[0]) ? allowed : []
  end
  def self.original_event?(map,id,troop)
    allowed=EVENTS[[map,id]];return false unless allowed && allowed.include?(troop) && !$game_self_switches[[map,id,'D']] && !$game_self_switches[[map,id,'B']]
    event=load_data(sprintf('Data/Map%03d.rvdata2',map)).events[id];return false unless event
    if map==37
      return false if BS2BuildProfile.full? && id==BS2BuildProfile.tier_event_id && !reviewed_full_origin?(event,id)
      return false unless event.pages.length==4 && random_page_tier(event.pages[0])==1 && random_page_tier(event.pages[1])==2
      tier=host_tier;return false if tier==0
      return (tier==1 ? allowed[0,3] : allowed[3,3]).include?(troop)
    end
    return false unless event.pages.length==3
    page=event.pages[0];c=page.condition
    page.trigger==2 && ![c.switch1_valid,c.switch2_valid,c.variable_valid,c.self_switch_valid,c.item_valid,c.actor_valid].any? && simple_page?(page.list,troop)
  rescue StandardError=>e;log('SOLO_EVENT_ERROR',e.class,e.message);false;end
  # nil = stale/malformed observation. Keep a distant interaction blocked
  # instead of falling back to a host-owned native fight on stale data.
  def self.guest_same_map_separated?(map,host)
    obs=BS2CoopEventInteraction.read_file('battle-observation.tsv','BS2OBS1')
    return nil unless obs && obs[0][2]=='2' && obs[0].length==8 && ['idle','ended','active'].include?(obs[0][4])
    if ['idle','ended'].include?(obs[0][4])
      return ($game_player.x-host[1]).abs+($game_player.y-host[2]).abs>5
    end
    row=obs[1].find{|v|v.start_with?("P\t")};a=row.to_s.split("\t")
    return nil unless a.length==5 && a[1..-1].all?{|v|v=~/\A[0-9]{1,6}\z/}
    m,x,y,guest=a[1..-1].map{|v|v.to_i}
    m==map && guest==0 && ($game_player.x-x).abs+($game_player.y-y).abs>5
  end
  def self.host_independent_available?(s)
    return true if $game_map.map_id!=s[:map]
    peer=BS2CoopGuestSlot.peer_position
    return false unless peer && peer[0]==s[:map]
    unless BS2CoopGuestSlot.battle_active?
      # An event can have been queued before its interpreter starts.
      # Do not approve the same event while that local start is pending.
      event=$game_map.events[s[:event]]
      return false unless BS2Progress.safe_map? && !$game_party.in_battle && event && !event.starting
      return ($game_player.x-peer[1]).abs+($game_player.y-peer[2]).abs>5
    end
    return false if BS2CoopGuestSlot.participating?
    origin=BS2CoopGuestSlot.origin
    return false unless origin && peer[0]==origin[0] && (peer[1]-origin[1]).abs+(peer[2]-origin[2]).abs>5
    # The same moving enemy can appear at different coordinates in two
    # clients, so do not lease the host's currently executing event ID.
    interpreter=$game_map.interpreter
    current_event=interpreter && interpreter.instance_variable_get(:@event_id)
    current_event!=s[:event]
  end
  def self.guest_event?(event)
    return false unless defined?(BS2Progress) && BS2Progress.saving_blocked? && $game_map && event
    return true if shared_guest_waiting?
    return true if @local && BS2CoopEventInteraction::ALL_KEYS.include?([$game_map.map_id,event.id])
    map=$game_map.map_id;id=event.id;troops=page_troops(event,map,id)
    return false unless !troops.empty? && BS2CoopEventInteraction.event_kind(event,map,id)==:battle
    host=defined?(BS2CoopFollowHost) ? BS2CoopFollowHost.host_position : nil
    return false unless host
    if host[0]==map
      separated=guest_same_map_separated?(map,host)
      return true if separated.nil? && ($game_player.x-host[1]).abs+($game_player.y-host[2]).abs>5
      return false unless separated
    end
    s=state;return true unless s && s[:role]==2 && s[:phase]=='idle' && BS2Progress.safe_map? && ($game_player.x-event.x).abs+($game_player.y-event.y).abs<=2
    troop=troops[rand(troops.length)]
    bag=BS2CoopGuestInventory.read_state;ch=BS2CoopGuestCharacter.read_state
    return true unless bag && bag[:bag] && ch && ch[:character] && $game_party.leader && $game_party.leader.id==ch[:character][:template]
    req=command('request',[map,id,troop,bag[:revision],ch[:revision]])
    @local={:req=>req,:map=>map,:event=>id,:troop=>troop,:time=>Time.now,:last_id=>s[:last_id],:result=>nil} if req
    true
  rescue StandardError=>e;log('SOLO_REQUEST_ERROR',e.class,e.message);true;end
  def self.host_event_blocked?(event)
    # Do not let a new event overtake host final shared-victory proof before
    # the reservation is visible. The currently running victory interpreter
    # continues; after a terminal block host can still explore alone.
    p=@shared_host_end
    return true if p && !p[:lease_id] && !p[:blocked] && (Time.now-p[:time]<20 || (p[:last_online] && Time.now-p[:last_online]<2))
    s=state || @last_state;s && s[:kind]!='death' && s[:role]==1 && s[:phase]!='idle' && $game_map && event && [s[:map],s[:event]]==[$game_map.map_id,event.id]
  end
  def self.host_tick(s)
    return if (defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?) || (defined?(BS2CoopReverseHostJoin) && BS2CoopReverseHostJoin.busy?)
    return unless s && s[:role]==1 && $game_party && $game_map
    tier=host_tier
    if @reported_tier!=tier || s[:tier]!=tier
      File.open(File.join(IPC,'solo-context.tsv'),'wb'){|f|f.puts(tier)};@reported_tier=tier
    end
    host_shared_tick(s)
    return if s[:phase]=='idle'
    bag=BS2CoopGuestInventory.read_state;ch=BS2CoopGuestCharacter.read_state
    return unless bag && ch && bag[:bag] && ch[:character]
    return if s[:phase]=='finished' && (bag[:revision]!=s[:bag_rev] || ch[:revision]!=s[:char_rev])
    return unless defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id && $game_actors
    actor=$game_actors[BS2CoopGuestSlot.guest_id];return unless actor
    if s[:kind]=='death'
      host_shared_import(s,actor,bag,ch)
      return
    end
    if s[:phase]=='requested' && @host_response!=s[:id]
      return if BS2CoopGuestInventory.instance_variable_get(:@pending) || BS2CoopGuestCharacter.instance_variable_get(:@pending)
      return unless BS2CoopGuestInventory.export==bag[:bag] && BS2CoopGuestCharacter.export==ch[:character]
      accepted= !$game_party.battle_members.include?(actor) || !BS2CoopGuestSlot.battle_active?
      accepted &&= host_independent_available?(s) && original_event?(s[:map],s[:event],s[:troop])
      @host_response=s[:id] if command('approve',[s[:id],accepted ? 1 : 0,bag[:revision],ch[:revision]])
      log('SOLO_HOST_APPROVAL',s[:id],accepted)
    elsif s[:phase]=='finished' && @host_applied!=s[:id] && BS2Progress.safe_map? && !BS2CoopGuestSlot.battle_active?
      old_bag=BS2CoopGuestInventory.export;old_char=BS2CoopGuestCharacter.export
      return unless old_bag && old_char
      key=[s[:map],s[:event],'D'];old_flag=$game_self_switches[key]
      begin
        raise 'solo bag import failed' unless BS2CoopGuestInventory.import_checkpoint(bag[:bag])
        ok=BS2CoopGuestInventory.with_bag{BS2CoopGuestCharacter.apply(actor,ch[:character])}
        raise 'solo character import failed' unless ok && BS2CoopGuestCharacter.export==ch[:character] && BS2CoopGuestInventory.export==bag[:bag]
        $game_self_switches[key]=true if s[:result]==0
        @host_applied=s[:id] if command('ack',[s[:id]])
        log('SOLO_HOST_APPLIED',s[:id],s[:result],actor.level,actor.hp,bag[:bag][:gold])
      rescue StandardError=>e
        BS2CoopGuestInventory.import_checkpoint(old_bag);BS2CoopGuestInventory.with_bag{BS2CoopGuestCharacter.apply(actor,old_char)};$game_self_switches[key]=old_flag
        log('SOLO_HOST_APPLY_ERROR',e.class,e.message)
      end
    end
  rescue StandardError=>e;log('SOLO_HOST_ERROR',e.class,e.message);end
  # Capture native actor HP before battle_end auto-restores defeated actors
  # to 1 HP. Force a final observation stats row while both still belong
  # to the authoritative native battle. No game state is simulated.
  def self.host_shared_observation_begin
    @shared_seen_dead=false;@shared_defeat_proof=nil
  end
  def self.host_shared_observed_stats
    return unless defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.participating?
    id=BS2CoopGuestSlot.guest_id;guest=id && $game_actors[id]
    @shared_seen_dead=true if guest && guest.hp==0 && guest.dead?
  end
  # The original process_defeat auto-restores all dead actors to 1 HP
  # before battle_end(2). Capture the real shared all-dead roster before
  # that native cleanup, not from stale end HP or a guest assertion.
  def self.host_shared_pre_defeat
    @shared_defeat_proof=nil
    return nil unless defined?(BS2CoopHostAttack) && defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.battle_active? && BS2CoopGuestSlot.participating? && !BS2CoopGuestSlot.host_left?
    return nil unless defined?(BS2CoopHostDeath) && BS2CoopHostDeath.respond_to?(:native_defeat_eligible?) && BS2CoopHostDeath.native_defeat_eligible?
    return nil unless BS2CoopHostAttack.instance_variable_get(:@active) && !BS2CoopHostAttack.instance_variable_get(:@disabled)
    id=BS2CoopGuestSlot.guest_id;guest=id && $game_actors[id];actors=$game_party.battle_members
    return nil unless guest && actors.include?(guest) && actors.size>=2 && actors.all?{|a|a.hp==0 && a.dead?}
    before=BS2CoopHostAttack.instance_variable_get(:@seq)
    BS2CoopHostAttack.observe_stats
    stats_seq=BS2CoopHostAttack.instance_variable_get(:@seq)
    return nil unless before.is_a?(Integer) && stats_seq==before+1 && !BS2CoopHostAttack.instance_variable_get(:@disabled)
    BS2CoopHostAttack.observe(:defeat_proof,['defeat_proof',id])
    proof_seq=BS2CoopHostAttack.instance_variable_get(:@seq)
    return nil unless proof_seq==stats_seq+1 && !BS2CoopHostAttack.instance_variable_get(:@disabled)
    @shared_defeat_proof={:guest=>id,:dead=>true,:proof_seq=>proof_seq}
    log('SHARED_HOST_DEFEAT_PROOF',proof_seq,id,actors.map{|a|a.id}.join(','))
    @shared_defeat_proof
  rescue StandardError=>e;log('SHARED_HOST_DEFEAT_PROOF_ERROR',e.class,e.message);nil;end
  def self.host_shared_clear_defeat_proof
    @shared_defeat_proof=nil
  end
  def self.host_shared_defeat_end
    p=@shared_defeat_proof
    return nil unless p && BS2CoopGuestSlot.battle_active? && BS2CoopGuestSlot.participating? && !BS2CoopGuestSlot.host_left? && BS2CoopGuestSlot.guest_id==p[:guest]
    return nil unless BS2CoopHostAttack.instance_variable_get(:@active) && !BS2CoopHostAttack.instance_variable_get(:@disabled)
    seq=BS2CoopHostAttack.instance_variable_get(:@seq);guest=$game_actors[p[:guest]]
    return nil unless seq.is_a?(Integer) && seq>=p[:proof_seq] && guest && [0,1].include?(guest.hp)
    p.merge(:battle_seq=>seq+1)
  rescue StandardError=>e;log('SHARED_HOST_DEFEAT_END_ERROR',e.class,e.message);nil;end
  def self.host_shared_pre_end(result)
    return host_shared_defeat_end if result==2
    return nil unless result==0 && defined?(BS2CoopHostAttack) && defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.battle_active? && BS2CoopGuestSlot.participating? && !BS2CoopGuestSlot.host_left?
    return nil unless BS2CoopHostAttack.instance_variable_get(:@active) && !BS2CoopHostAttack.instance_variable_get(:@disabled)
    id=BS2CoopGuestSlot.guest_id;guest=id && $game_actors[id]
    return nil unless guest && $game_party.battle_members.include?(guest)
    dead=guest.hp==0 && guest.dead?
    return nil unless dead || (guest.hp>0 && guest.alive?)
    # A guest who never died does not need a synchronization lease.
    return nil if !dead && !@shared_seen_dead
    return nil if dead && !$game_party.battle_members.any?{|a|a.id!=id && a.alive? && a.hp>0}
    before=BS2CoopHostAttack.instance_variable_get(:@seq)
    BS2CoopHostAttack.observe_stats
    after=BS2CoopHostAttack.instance_variable_get(:@seq)
    return nil unless before.is_a?(Integer) && after==before+1 && !BS2CoopHostAttack.instance_variable_get(:@disabled)
    {:guest=>id,:dead=>dead,:battle_seq=>after+1}
  rescue StandardError=>e;log('SHARED_HOST_PRE_END_ERROR',e.class,e.message);nil;end
  def self.host_shared_post_end(proof)
    return unless proof
    actual=BS2CoopHostAttack.instance_variable_get(:@seq)
    guest=$game_actors[proof[:guest]]
    return unless guest && actual==proof[:battle_seq] && !BS2CoopHostAttack.instance_variable_get(:@active)
    @shared_host_end=proof.merge(:time=>Time.now,:attempts=>0,:req=>nil,:blocked=>false)
    if (proof[:dead] && ![0,1].include?(guest.hp)) || (!proof[:dead] && guest.hp<=0)
      @shared_host_end[:blocked]=true
      log('SHARED_HOST_FINAL_HP_UNSUPPORTED',guest.hp,proof[:battle_seq]);return
    end
    log('SHARED_HOST_END_PROOF',proof[:battle_seq],proof[:guest],proof[:dead],guest.hp)
  rescue StandardError=>e;log('SHARED_HOST_POST_END_ERROR',e.class,e.message);end
  def self.host_shared_tick(s)
    p=@shared_host_end
    return unless p && s && s[:role]==1
    p[:last_online]=Time.now
    if s[:kind]=='death' && s[:battle_seq]==p[:battle_seq]
      if s[:phase]=='idle'
        if ['applied','not_needed'].include?(s[:outcome])
          @shared_host_end=nil;log('SHARED_HOST_SETTLED',s[:battle_seq],s[:outcome]);return
        elsif s[:outcome]=='cancelled'
          p[:blocked]=true
          log('SHARED_HOST_CANCELLED',s[:battle_seq]) unless p[:cancel_logged]
          p[:cancel_logged]=true;return
        end
      else
        p[:lease_id]=s[:id]
        return
      end
    end
    return if p[:blocked] || p[:lease_id]
    observation=BS2CoopHostAttack.current_observation
    if observation && observation[0]>p[:battle_seq]
      p[:blocked]=true;log('SHARED_HOST_RESERVATION_OVERTAKEN',p[:battle_seq]);return
    end
    # Native victory dialogue/interpreter can legitimately be long.
    # Do not expire proof merely because the player reads it slowly.
    return unless s[:phase]=='idle' && BS2Progress.safe_map? && !BS2CoopGuestSlot.battle_active?
    # The host's original loss event owns local recovery. Do not reserve
    # guest state until the host adapter has restored the isolated clone.
    return if defined?(BS2CoopHostDeath) && BS2CoopHostDeath.busy?
    return unless observation && observation[0]==p[:battle_seq] && observation[1]=='ended'
    if p[:req]
      return unless rejected?(p[:req]) && (!p[:sent_at] || Time.now-p[:sent_at]>2)
      if p[:attempts]>=3
        p[:blocked]=true;log('SHARED_HOST_RESERVATION_REJECTED',p[:battle_seq]);return
      end
      p[:req]=nil
    end
    return if BS2CoopGuestInventory.instance_variable_get(:@pending) || BS2CoopGuestCharacter.instance_variable_get(:@pending)
    bag=BS2CoopGuestInventory.read_state;ch=BS2CoopGuestCharacter.read_state
    return unless bag && ch && bag[:role]==1 && ch[:role]==1 && bag[:bag] && ch[:character]
    return unless BS2CoopGuestInventory.export==bag[:bag] && BS2CoopGuestCharacter.export==ch[:character]
    hp=ch[:character][:hp]
    return unless p[:dead] ? [0,1].include?(hp) : hp>0
    kind=p[:dead] ? 'death_start' : 'death_release'
    p[:req]=command(kind,[p[:battle_seq],p[:guest],bag[:revision],ch[:revision],p[:dead] ? 1 : 0])
    if p[:req];p[:attempts]+=1;p[:sent_at]=Time.now;end
    log('SHARED_HOST_RESERVED_SENT',kind,p[:battle_seq],bag[:revision],ch[:revision]) if p[:req]
  rescue StandardError=>e;log('SHARED_HOST_RESERVATION_ERROR',e.class,e.message);end
  def self.host_shared_import(s,actor,bag,ch)
    return unless s[:phase]=='finished' && s[:result]==2 && !s[:host_applied] && BS2Progress.safe_map? && !BS2CoopGuestSlot.battle_active?
    return unless bag[:revision]==s[:bag_rev] && ch[:revision]==s[:char_rev]
    if @shared_host_import_id!=s[:id]
      old_bag=BS2CoopGuestInventory.export;old_char=BS2CoopGuestCharacter.export
      return unless old_bag && old_char
      begin
        unless old_bag==bag[:bag] && old_char==ch[:character]
          raise 'shared death bag import failed' unless BS2CoopGuestInventory.import_checkpoint(bag[:bag])
          ok=BS2CoopGuestInventory.with_bag{BS2CoopGuestCharacter.apply(actor,ch[:character])}
          raise 'shared death character import failed' unless ok && BS2CoopGuestCharacter.export==ch[:character] && BS2CoopGuestInventory.export==bag[:bag]
        end
        @shared_host_import_id=s[:id]
        log('SHARED_HOST_IMPORTED',s[:id],actor.hp,bag[:bag][:gold])
      rescue StandardError=>e
        BS2CoopGuestInventory.import_checkpoint(old_bag)
        BS2CoopGuestInventory.with_bag{BS2CoopGuestCharacter.apply(actor,old_char)}
        log('SHARED_HOST_IMPORT_ERROR',e.class,e.message);return
      end
    end
    return unless BS2CoopGuestCharacter.export==ch[:character] && BS2CoopGuestInventory.export==bag[:bag]
    return if @shared_host_ack_at && Time.now-@shared_host_ack_at<2 && @shared_host_ack_id==s[:id]
    if command('ack',[s[:id]]);@shared_host_ack_id=s[:id];@shared_host_ack_at=Time.now;end
  rescue StandardError=>e;log('SHARED_HOST_ACK_ERROR',e.class,e.message);end
  def self.shared_guest_waiting?
    p=@local;p && p[:kind]=='shared_death'
  end
  def self.shared_guest_begin(seq=nil,lease=nil,minimum_seq=0)
    return if @local
    @local={:kind=>'shared_death',:battle_seq=>seq,:lease_id=>lease,:minimum_seq=>minimum_seq,:result=>2,:event=>0,:time=>Time.now,:notice=>'Waiting for battle settlement'}
    log('SHARED_GUEST_WAIT',seq || 0,lease || 0)
  end
  def self.shared_guest_preview_end(snap,seen_dead,preview_seq)
    return if @local || !snap || !defined?(BS2CoopNativePreview)
    obs=BS2CoopNativePreview.read_file('battle-observation.tsv','BS2OBS1')
    if obs && obs[0].length==8 && obs[0][4]=='ended' && ['0','2'].include?(obs[0][6]) && obs[0][5].to_i==snap[:troop] && !obs[1].include?("H\t1")
      row=obs[1].find{|v|v.start_with?("P\t")}.to_s.split("\t")
      if row.length==5 && row[4]=~/\A[0-9]{1,6}\z/ && row[4].to_i>0 && $game_party.all_members.any?{|a|a.id==row[4].to_i}
        id=row[4].to_i
        actor=$game_actors[id]
        last=BS2CoopNativePreview.read_file('battle-stats.tsv','BS2STATS1')
        dead_in_final=last && last[0][3]==obs[0][3] && last[1].any?{|line|v=line.split("\t");v.length==9 && v[0]=='A' && v[1].to_i==id && v[3]=='0'}
        if obs[0][6]=='2'
          # Only the native all-dead proof from process_defeat can reserve a
          # result2 guest. Final stats may already contain native 1 HP.
          proof=obs[1].find{|v|v.start_with?("D\t")}.to_s.split("\t")
          if proof.length==3 && proof[1]=~/\A[0-9]{1,16}\z/ && proof[2]=~/\A[0-9]{1,6}\z/ && proof[1].to_i>0 && proof[1].to_i<obs[0][3].to_i && proof[2].to_i==id
            shared_guest_begin(obs[0][3].to_i)
          end
        else
          # Do not freeze a healthy guest merely because the host is dead.
          shared_guest_begin(obs[0][3].to_i) if seen_dead || (actor && actor.hp==0) || dead_in_final
        end
      end
    elsif !obs && snap[:participation]
      # Connection ended during a preview. Do not return a possibly dead
      # participant to uncontrolled map updates or infer a free revival.
      id=snap[:participation][:guest];a=$game_actors[id]
      if a && a.hp==0
        shared_guest_begin(nil,nil,preview_seq.to_i)
        @local[:notice]='Disconnected - waiting for battle result'
      end
    end
  rescue StandardError=>e;log('SHARED_GUEST_PREVIEW_END_ERROR',e.class,e.message);end
  def self.shared_guest_import(s)
    bag=BS2CoopGuestInventory.read_state;ch=BS2CoopGuestCharacter.read_state
    return false unless bag && ch && bag[:role]==2 && ch[:role]==2 && bag[:bag] && ch[:character] && bag[:revision]==s[:bag_rev] && ch[:revision]==s[:char_rev]
    return false unless guest_restore
    actor=$game_party.leader
    BS2CoopGuestCharacter.capture(actor,actor.id)==ch[:character] && BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==bag[:bag]
  end
  def self.shared_guest_block(reason)
    p=@local;return unless p
    if p[:death_before]
      unless restore_defeat_snapshot(p)
        p[:notice]='Death recovery failed - keep waiting';return
      end
      log('SHARED_GUEST_ROLLBACK',p[:lease_id] || 0,reason)
    end
    p[:blocked]=true;p[:notice]='Death pending - connection or settlement failed'
    log('SHARED_GUEST_BLOCKED',reason) unless p[:blocked_logged]
    p[:blocked_logged]=true
  end
  # Return true only while the original death common event needs native map
  # updates. All other pending phases use Scene_Base update_basic only.
  def self.shared_guest_pre_update(s)
    if !@local && s && s[:role]==2 && s[:kind]=='death' && ['active','finished'].include?(s[:phase])
      shared_guest_begin(s[:battle_seq],s[:id])
    end
    return :normal unless shared_guest_waiting?
    p=@local
    unless s && s[:role]==2
      p[:notice]='Disconnected - waiting for settlement';return :hold
    end
    return :hold if p[:blocked]
    if s[:kind]!='death'
      p[:notice]='Waiting for matching battle settlement';return :hold
    end
    if p[:battle_seq].nil? && s[:battle_seq]>0
      # A fresh typed host result is authoritative only if it is newer than
      # the local preview. Normal connected exits already know exact seq.
      return :hold unless ['active','finished'].include?(s[:phase]) && s[:battle_seq]>p[:minimum_seq].to_i
      p[:battle_seq]=s[:battle_seq]
    end
    return :hold unless p[:battle_seq]==s[:battle_seq]
    if s[:phase]=='idle'
      if p[:lease_id] && s[:last_id]==p[:lease_id] && s[:outcome]=='cancelled'
        shared_guest_block('server cancelled death');return :hold
      end
      if ['applied','not_needed'].include?(s[:outcome]) && (!p[:lease_id] || p[:lease_id]==s[:last_id])
        if s[:outcome]=='applied' && !p[:committed]
          p[:notice]='Committed death needs recovery - keep waiting';return :hold
        end
        # Successful ACK means the exact locked revisions were already
        # imported. Do not demand old revisions after the server unlocks.
        if p[:ack_req] || shared_guest_import(s)
          @local=nil;log('SHARED_GUEST_SETTLED',s[:last_id],s[:outcome]);return :normal
        end
      end
      return :hold
    end
    return :hold if p[:lease_id] && p[:lease_id]!=s[:id]
    p[:lease_id]=s[:id]
    if s[:phase]=='finished'
      if s[:result]==2 && !p[:death_done] && !p[:committed]
        p[:notice]='Committed death needs local recovery - keep waiting';return :hold
      end
      # The server atomically committed; do not restore the old map even if
      # host import/guest ACK is delayed or disconnected afterward.
      p[:committed]=true;p[:death_before]=nil if s[:result]==2
      p[:notice]='Waiting for synchronized recovery'
      return :hold unless shared_guest_import(s)
      return :hold unless s[:host_applied]
      if !p[:ack_at] || Time.now-p[:ack_at]>2
        p[:ack_req]=command('death_ack',[s[:id],s[:bag_rev],s[:char_rev]])
        p[:ack_at]=Time.now if p[:ack_req]
      end
      return :hold
    end
    return :hold unless s[:phase]=='active'
    if p[:failed] || rejected?(p[:finish_req])
      p[:cancel_req]=command('cancel',[s[:id]]) unless p[:cancel_req]
      p[:notice]='Death recovery failed - waiting for rollback';return :hold
    end
    if !p[:death_started]
      p[:notice]='Preparing original bonfire recovery'
      return :hold unless BS2Progress.safe_map? && shared_guest_import(s)
      hp=$game_party.leader.hp
      unless [0,1].include?(hp)
        p[:failed]=true;return :hold
      end
      p[:started]=true
      unless start_defeat_sequence(s);p[:failed]=true;return :hold;end
      p[:notice]='Native death recovery'
      return :run
    end
    if death_sequence_running?
      return :run unless BS2Progress.safe_map?
      complete_defeat_sequence
      return :hold
    end
    if p[:death_done] && !p[:failed]
      p[:notice]='Waiting for death commit'
      finish_native(s)
    end
    :hold
  rescue StandardError=>e
    log('SHARED_GUEST_SETTLEMENT_ERROR',e.class,e.message)
    if @local && !@local[:committed]
      recover_death_error(e) if death_sequence_running?
      @local[:failed]=true
    end
    :hold
  end
  def self.shared_guest_notice
    p=@local;p && p[:kind]=='shared_death' ? p[:notice] : nil
  end
  def self.guest_restore
    b=BS2CoopGuestInventory.read_state;c=BS2CoopGuestCharacter.read_state
    return false unless b && b[:bag] && c && c[:character] && $game_party.leader && $game_party.leader.id==c[:character][:template]
    BS2CoopGuestInventory.apply_party(b[:bag]);BS2CoopGuestCharacter.apply($game_party.leader,c[:character])
  end
  def self.start_native(s)
    p=@local
    return false unless p && BS2Progress.safe_map? && $game_map.map_id==s[:map]
    event=$game_map.events[s[:event]]
    unless event && BS2CoopEventInteraction.event_kind(event,s[:map],s[:event])==:battle && page_troops(event,s[:map],s[:event]).include?(s[:troop]) && ($game_player.x-event.x).abs+($game_player.y-event.y).abs<=2
      log('SOLO_START_PAGE_CHANGED',event && BS2CoopEventInteraction.event_kind(event,s[:map],s[:event]),$game_player.x,$game_player.y,event && event.x,event && event.y)
      return false
    end
    bag=BS2CoopGuestInventory.read_state;ch=BS2CoopGuestCharacter.read_state
    return :waiting unless bag && ch && bag[:bag] && ch[:character] && bag[:revision]==s[:bag_rev] && ch[:revision]==s[:char_rev]
    ok=guest_restore
    actual_char=BS2CoopGuestCharacter.capture($game_party.leader,ch[:character][:template]);actual_bag=BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)
    unless ok && actual_char==ch[:character] && actual_bag==bag[:bag]
      log('SOLO_START_STATE_MISMATCH',ok,actual_char.inspect,ch[:character].inspect,actual_bag==bag[:bag])
      return false
    end
    if [s[:map],s[:event],s[:troop]]==[29,24,177]
      return false unless $game_player.respond_to?(:reset_stealth)
      $game_player.reset_stealth
    end
    @running=true;p[:started]=true;p[:lease_id]=s[:id];p[:base_bag_rev]=s[:bag_rev];p[:base_char_rev]=s[:char_rev]
    BattleManager.setup(s[:troop],true,true)
    SceneManager.call(Scene_Battle)
    log('SOLO_NATIVE_START',s[:id],s[:map],s[:troop],$game_party.leader.id)
    true
  rescue StandardError=>e;@running=false;log('SOLO_NATIVE_START_ERROR',e.class,e.message);false;end
  def self.native_end(result)
    return unless @running && @local
    @running=false;@local[:result]=result;log('SOLO_NATIVE_END',result)
  end
  # Defeat in a native guest battle must run the same local game common
  # event as the reviewed original battle pages, not a host-side death.
  def self.start_defeat_sequence(s)
    p=@local;return false unless p && p[:result]==2 && !p[:death_started]
    p[:death_started]=true
    common=$data_common_events[11]
    if !common || !common.list || !$game_map.interpreter
      log('SOLO_DEATH_FALLBACK unavailable');p[:death_done]=true;return false
    end
    p[:death_before]=Marshal.dump(DataManager.make_save_contents)
    p[:death_character]=BS2CoopGuestCharacter.capture($game_party.leader,$game_party.leader.id)
    p[:death_map]=$game_map.map_id;p[:death_gold]=$game_party.gold
    $game_map.interpreter.setup(common.list,p[:event])
    log('SOLO_NATIVE_DEATH_SEQUENCE_START',s[:id],p[:death_map]);true
  rescue StandardError=>e
    unless recover_death_error(e)
      p[:death_done]=true if p;log('SOLO_DEATH_FALLBACK',e.class,e.message)
    end
    false
  end
  def self.death_sequence_running?
    p=@local;p && p[:death_started] && !p[:death_done]
  end
  def self.restore_defeat_snapshot(p)
    return false unless p && p[:death_before]
    DataManager.extract_save_contents(Marshal.load(p[:death_before]));$game_message=Game_Message.new;$game_temp=Game_Temp.new
    SceneManager.goto(Scene_Map)
    p[:death_before]=nil;p[:death_done]=true;true
  rescue StandardError=>e
    log('SOLO_DEATH_RECOVERY_ERROR',e.class,e.message);false
  end
  def self.recover_death_error(error)
    p=@local;return false unless p && p[:death_started] && !p[:death_done] && p[:death_before]
    return false unless restore_defeat_snapshot(p)
    p[:failed]=true if p[:kind]=='shared_death'
    log('SOLO_NATIVE_DEATH_RECOVERED',error.class,error.message);true
  end
  def self.complete_defeat_sequence
    p=@local;return unless death_sequence_running?
    old=p[:death_character];actor=$game_party.leader
    unless actor && old && actor.id==old[:template] && actor.class_id==old[:class_id]
      recover_death_error(RuntimeError.new('guest identity changed in death sequence'));return
    end
    value=BS2CoopGuestCharacter.capture(actor,actor.id)
    unless value[:equips]==old[:equips] && value[:exp]==old[:exp] && value[:level]==old[:level] && $game_party.gold<=p[:death_gold]
      recover_death_error(RuntimeError.new('unsupported death sequence character change'));return
    end
    # Keep the pre-death map snapshot until the server confirms this lease.
    # A rejected or disconnected finish must not keep a free local respawn.
    p[:death_done]=true
    log('SOLO_NATIVE_DEATH_SEQUENCE_DONE',p[:death_map],$game_map.map_id,actor.hp,$game_party.gold)
  rescue StandardError=>e
    recover_death_error(e)
  end
  def self.finish_native(s)
    p=@local;actor=$game_party.leader;return unless p && actor && !p[:finish_req]
    ch=BS2CoopGuestCharacter.capture(actor,actor.id);b=BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)
    rows=[];{:item=>'I',:weapon=>'W',:armor=>'A'}.each{|k,code|b[k].keys.sort.each{|i|rows<<['B',code,i,b[k][i]]}}
    ch[:equips].each{|slot,kind,id|rows<<['C',slot,BS2CoopGuestCharacter::CODES.keys.find{|k|BS2CoopGuestCharacter::CODES[k]==kind},id]}
    args=[s[:id],p[:result],b[:gold]]+BS2CoopGuestCharacter::FIELDS.map{|k|ch[k]}
    p[:finish_req]=command('finish',args,rows);log('SOLO_NATIVE_RESULT',p[:result],ch[:level],ch[:exp],ch[:hp],b[:gold]) if p[:finish_req]
  end
  def self.guest_tick(s)
    return if shared_guest_waiting?
    return unless s && s[:role]==2 && BS2Progress.saving_blocked? && $game_party && BS2Progress.safe_map?
    if @guest_context_tier!=s[:tier]
      @guest_context_tier=s[:tier]
      $game_map.need_refresh=true if $game_map.map_id==37
    end
    p=@local
    if !p
      command('cancel',[s[:id]]) if s[:kind]!='death' && ['requested','active'].include?(s[:phase])
      return
    end
    if s[:phase]=='idle'
      if s[:last_id]>p[:last_id] || rejected?(p[:req]) || Time.now-p[:time]>25
        if p[:started]
          applied=s[:last_id]==p[:lease_id] && s[:outcome]=='applied'
          if applied
            b=BS2CoopGuestInventory.read_state;c=BS2CoopGuestCharacter.read_state
            return unless b && c && b[:revision]>p[:base_bag_rev] && c[:revision]>p[:base_char_rev]
          elsif p[:death_before]
            # Rebuild the map from the pre-death snapshot before importing
            # authoritative character and bag state on the next safe frame.
            if restore_defeat_snapshot(p)
              log('SOLO_NATIVE_DEATH_CANCEL_ROLLBACK',s[:last_id],s[:outcome])
            end
            return
          end
          return unless guest_restore
          p[:death_before]=nil
          $game_self_switches[[p[:map],p[:event],'D']]=true if applied && p[:result]==0
        end
        log('SOLO_GUEST_SETTLED',s[:outcome]);@local=nil;@running=false
      end
      return
    end
    return unless [s[:map],s[:event],s[:troop]]==[p[:map],p[:event],p[:troop]]
    if s[:phase]=='active'
      if !p[:started]
        unless start_native(s);p[:cancel_req]=command('cancel',[s[:id]]) unless p[:cancel_req];end
      elsif !p[:result].nil?
        if p[:result]==2 && !p[:death_started]
          start_defeat_sequence(s);return
        elsif p[:result]==2 && !p[:death_done]
          complete_defeat_sequence;return
        end
        if rejected?(p[:finish_req]);p[:cancel_req]=command('cancel',[s[:id]]) unless p[:cancel_req]
        else;finish_native(s);end
      end
    end
  rescue StandardError=>e;log('SOLO_GUEST_ERROR',e.class,e.message);end
end
if defined?(Game_Event)
  class Game_Event
    # Scope the host's encounter tier to these exact enemy pages only.
    # Never overwrite the guest's underlying story switch or variable.
    alias_method :bs2_solo_orig_conditions,:conditions_met?
    def conditions_met?(page)
      if @map_id==37 && BS2CoopSolo::EVENTS.has_key?([@map_id,id]) && defined?(BS2Progress) && BS2Progress.saving_blocked?
        tier=BS2CoopSolo.random_page_tier(page);s=BS2CoopSolo.state
        return s[:tier]==tier if tier && s && s[:role]==2 && s[:tier]>=0
      end
      bs2_solo_orig_conditions(page)
    end
    alias_method :bs2_solo_orig_start,:start
    def start(*args,&block)
      return if BS2CoopSolo.host_event_blocked?(self) || BS2CoopSolo.guest_event?(self)
      bs2_solo_orig_start(*args,&block)
    end
  end
end
if defined?(Scene_Base)
  class Scene_Base
    if method_defined?(:check_gameover)
      alias_method :bs2_shared_death_orig_gameover,:check_gameover
      def check_gameover(*args,&block)
        return if BS2CoopSolo.shared_guest_waiting?
        bs2_shared_death_orig_gameover(*args,&block)
      end
    end
    alias_method :bs2_solo_basic,:update_basic
    def update_basic(*args,&block)
      r=bs2_solo_basic(*args,&block);@bs2_solo_ticks=(@bs2_solo_ticks||0)+1
      BS2CoopSolo.host_tick(BS2CoopSolo.state) if @bs2_solo_ticks%12==1
      r
    end
  end
end
if defined?(Scene_Map)
  class Scene_Map
    alias_method :bs2_solo_map,:update
    def update(*args,&block)
      gate=BS2CoopSolo.shared_guest_pre_update(BS2CoopSolo.state)
      if gate==:hold
        return if scene_changing?
        update_basic
        bs2_shared_death_notice
        return
      end
      bs2_shared_death_notice if gate==:run || @bs2_shared_death_sprite
      r=bs2_solo_map(*args,&block);@bs2_solo_map_ticks=(@bs2_solo_map_ticks||0)+1
      BS2CoopSolo.guest_tick(BS2CoopSolo.state) if @bs2_solo_map_ticks%6==1 && SceneManager.scene_is?(Scene_Map)
      r
    rescue StandardError=>e
      raise unless BS2CoopSolo.recover_death_error(e)
    end
    def bs2_shared_death_notice
      text=BS2CoopSolo.shared_guest_notice
      unless text
        bs2_shared_death_dispose
        return
      end
      return if text==@bs2_shared_death_text && @bs2_shared_death_sprite
      bs2_shared_death_dispose
      @bs2_shared_death_text=text
      @bs2_shared_death_sprite=Sprite.new
      b=Bitmap.new([Graphics.width-16,420].min,32)
      @bs2_shared_death_sprite.bitmap=b;@bs2_shared_death_sprite.x=8;@bs2_shared_death_sprite.y=8;@bs2_shared_death_sprite.z=700
      b.fill_rect(0,0,b.width,b.height,Color.new(0,0,0,200));b.font.size=16;b.draw_text(0,0,b.width,b.height,text,1)
    rescue StandardError=>e;BS2CoopSolo.log('SHARED_GUEST_NOTICE_ERROR',e.class,e.message);end
    def bs2_shared_death_dispose
      if @bs2_shared_death_sprite && !@bs2_shared_death_sprite.disposed?
        @bs2_shared_death_sprite.bitmap.dispose if @bs2_shared_death_sprite.bitmap && !@bs2_shared_death_sprite.bitmap.disposed?
        @bs2_shared_death_sprite.dispose
      end
      @bs2_shared_death_sprite=nil;@bs2_shared_death_text=nil
    end
    if method_defined?(:terminate)
      alias_method :bs2_shared_death_orig_map_terminate,:terminate
      def terminate(*args,&block)
        bs2_shared_death_dispose
        bs2_shared_death_orig_map_terminate(*args,&block)
      end
    end
    if method_defined?(:update_call_menu)
      alias_method :bs2_shared_death_orig_menu,:update_call_menu
      def update_call_menu(*args,&block)
        return if BS2CoopSolo.shared_guest_waiting?
        bs2_shared_death_orig_menu(*args,&block)
      end
    end
  end
end
if defined?(Game_Player) && Game_Player.method_defined?(:move_by_input)
  class Game_Player
    alias_method :bs2_shared_death_orig_input,:move_by_input
    def move_by_input(*args,&block)
      return if BS2CoopSolo.shared_guest_waiting?
      bs2_shared_death_orig_input(*args,&block)
    end
  end
end
if defined?(BS2CoopHostAttack)
  class << BS2CoopHostAttack
    alias_method :bs2_shared_death_orig_observation_begin,:begin_battle
    def begin_battle(*args,&block)
      BS2CoopSolo.host_shared_observation_begin
      bs2_shared_death_orig_observation_begin(*args,&block)
    end
    alias_method :bs2_shared_death_orig_observe_stats,:observe_stats
    def observe_stats(*args,&block)
      seq=@seq
      r=bs2_shared_death_orig_observe_stats(*args,&block)
      BS2CoopSolo.host_shared_observed_stats if @seq==seq+1 && !@disabled
      r
    end
  end
end
if defined?(Scene_CoopGuestPreview)
  class Scene_CoopGuestPreview
    alias_method :bs2_shared_death_orig_preview_update,:update
    def update(*args,&block)
      r=bs2_shared_death_orig_preview_update(*args,&block)
      if @swapped
        snap=BS2CoopNativePreview.snapshot
        meta=snap && snap[:participation]
        a=meta && $game_actors[meta[:guest]]
        @bs2_shared_seen_dead=true if a && a.hp==0
      end
      r
    end
    alias_method :bs2_shared_death_orig_preview_terminate,:terminate
    def terminate(*args,&block)
      BS2CoopSolo.shared_guest_preview_end(@snapshot,@bs2_shared_seen_dead,@seq) if @swapped
      bs2_shared_death_orig_preview_terminate(*args,&block)
    end
  end
end
if defined?(BattleManager) && BattleManager.respond_to?(:process_defeat)
  class << BattleManager
    alias_method :bs2_shared_defeat_orig_process_defeat,:process_defeat
    def process_defeat(*args,&block)
      BS2CoopSolo.host_shared_pre_defeat
      bs2_shared_defeat_orig_process_defeat(*args,&block)
    ensure
      BS2CoopSolo.host_shared_clear_defeat_proof
    end
  end
end
if defined?(BattleManager) && BattleManager.respond_to?(:battle_end)
  class << BattleManager
    alias_method :bs2_solo_orig_end,:battle_end
    def battle_end(result,*args,&block)
      proof=BS2CoopSolo.host_shared_pre_end(result)
      r=bs2_solo_orig_end(result,*args,&block)
      BS2CoopSolo.host_shared_post_end(proof)
      BS2CoopSolo.native_end(result);r
    end
  end
end
BS2CoopSolo.log('HOOK installed')
