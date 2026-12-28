# encoding: UTF-8
# Experimental exclusive native guest battle. No second damage simulation.
module BS2CoopSolo
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  EVENTS={[47,7]=>129,[51,13]=>1,[51,14]=>1,[51,15]=>3,[51,16]=>4,[53,15]=>8,[53,16]=>8,[53,17]=>8,[53,19]=>4,[53,20]=>8,[53,21]=>8}
  @local=nil;@counter=0;@host_response=nil;@host_applied=nil;@running=false
  def self.log(*v);File.open(File.join(ROOT,'solo.log'),'ab'){|f|f.puts(v.join(' '))};rescue StandardError;nil;end
  def self.state
    path=File.join(IPC,'solo-status.tsv');return nil if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f|f.read(513)};return nil unless raw.bytesize<=512 && raw[-1,1]=="\n"
    a=raw.strip.split("\t");return nil unless a.length==13 && a[0]=='BS2SOLO1' && a[1]=='online' && ['1','2'].include?(a[2]) && ['idle','requested','active','finished'].include?(a[3])
    return nil unless a[4..9].all?{|v|v=~/\A[0-9]{1,16}\z/} && a[10]=~/\A(?:-1|0|1|2)\z/ && a[11]=~/\A[0-9]{1,16}\z/
    @last_state={:role=>a[2].to_i,:phase=>a[3],:id=>a[4].to_i,:map=>a[5].to_i,:event=>a[6].to_i,:troop=>a[7].to_i,:bag_rev=>a[8].to_i,:char_rev=>a[9].to_i,:result=>a[10].to_i,:last_id=>a[11].to_i,:outcome=>a[12]}
  rescue IOError,SystemCallError;nil;end
  def self.locked?;s=state;s && s[:phase]!='idle';end
  def self.host_locked?;s=state || @last_state;s && s[:role]==1 && s[:phase]!='idle';end
  def self.host_combat_locked?;s=state || @last_state;s && s[:role]==1 && ['active','finished'].include?(s[:phase]);end
  def self.owns_flag?(parts)
    s=state || @last_state;s && s[:phase]!='idle' && parts==[s[:map],s[:event],'D']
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
    return false unless list && list.map{|c|c.code}==[117,301,601,123,0,602,123,0,603,117,0,604,0]
    list[0].parameters==[49] && list[1].parameters==[0,troop,true,true] && list[3].parameters==['D',0] && list[6].parameters==['B',0] && list[9].parameters==[11]
  end
  def self.original_event?(map,id,troop)
    return false unless EVENTS[[map,id]]==troop && !$game_self_switches[[map,id,'D']]
    event=load_data(sprintf('Data/Map%03d.rvdata2',map)).events[id];return false unless event && event.pages.length==3
    page=event.pages[0];c=page.condition
    page.trigger==2 && ![c.switch1_valid,c.switch2_valid,c.variable_valid,c.self_switch_valid,c.item_valid,c.actor_valid].any? && simple_page?(page.list,troop)
  rescue StandardError=>e;log('SOLO_EVENT_ERROR',e.class,e.message);false;end
  def self.guest_far_from_host_fight?(map)
    obs=BS2CoopEventInteraction.read_file('battle-observation.tsv','BS2OBS1')
    return false unless obs && obs[0][2]=='2' && obs[0][4]=='active'
    row=obs[1].find{|v|v.start_with?("P\t")};a=row.to_s.split("\t")
    return false unless a.length==5 && a[1..-1].all?{|v|v=~/\A[0-9]{1,6}\z/}
    m,x,y,guest=a[1..-1].map{|v|v.to_i}
    m==map && guest==0 && ($game_player.x-x).abs+($game_player.y-y).abs>5
  end
  def self.host_independent_available?(s)
    return true if $game_map.map_id!=s[:map]
    return false unless BS2CoopGuestSlot.battle_active? && !BS2CoopGuestSlot.participating?
    origin=BS2CoopGuestSlot.origin;peer=BS2CoopGuestSlot.peer_position
    return false unless origin && peer && peer[0]==origin[0] && (peer[1]-origin[1]).abs+(peer[2]-origin[2]).abs>5
    # The same moving enemy can appear at different coordinates in two
    # clients, so do not lease the host's currently executing event ID.
    interpreter=$game_map.interpreter
    current_event=interpreter && interpreter.instance_variable_get(:@event_id)
    current_event!=s[:event]
  end
  def self.guest_event?(event)
    return false unless defined?(BS2Progress) && BS2Progress.saving_blocked? && $game_map && event
    return true if @local && BS2CoopEventInteraction::ALL_KEYS.include?([$game_map.map_id,event.id])
    map=$game_map.map_id;id=event.id;troop=EVENTS[[map,id]]
    return false unless troop && BS2CoopEventInteraction.event_kind(event,map,id)==:battle
    host=defined?(BS2CoopFollowHost) ? BS2CoopFollowHost.host_position : nil
    return false unless host && (host[0]!=map || guest_far_from_host_fight?(map))
    s=state;return true unless s && s[:role]==2 && s[:phase]=='idle' && BS2Progress.safe_map? && ($game_player.x-event.x).abs+($game_player.y-event.y).abs<=2 && simple_page?(event.instance_variable_get(:@list),troop)
    bag=BS2CoopGuestInventory.read_state;ch=BS2CoopGuestCharacter.read_state
    return true unless bag && bag[:bag] && ch && ch[:character] && $game_party.leader && $game_party.leader.id==ch[:character][:template]
    req=command('request',[map,id,troop,bag[:revision],ch[:revision]])
    @local={:req=>req,:map=>map,:event=>id,:troop=>troop,:time=>Time.now,:last_id=>s[:last_id],:result=>nil} if req
    true
  rescue StandardError=>e;log('SOLO_REQUEST_ERROR',e.class,e.message);true;end
  def self.host_event_blocked?(event)
    s=state || @last_state;s && s[:role]==1 && s[:phase]!='idle' && $game_map && event && [s[:map],s[:event]]==[$game_map.map_id,event.id]
  end
  def self.host_tick(s)
    return unless s && s[:role]==1 && $game_party && $game_map
    return if s[:phase]=='idle'
    bag=BS2CoopGuestInventory.read_state;ch=BS2CoopGuestCharacter.read_state
    return unless bag && ch && bag[:bag] && ch[:character]
    return if s[:phase]=='finished' && (bag[:revision]!=s[:bag_rev] || ch[:revision]!=s[:char_rev])
    return unless defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id && $game_actors
    actor=$game_actors[BS2CoopGuestSlot.guest_id];return unless actor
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
  def self.guest_restore
    b=BS2CoopGuestInventory.read_state;c=BS2CoopGuestCharacter.read_state
    return false unless b && b[:bag] && c && c[:character] && $game_party.leader && $game_party.leader.id==c[:character][:template]
    BS2CoopGuestInventory.apply_party(b[:bag]);BS2CoopGuestCharacter.apply($game_party.leader,c[:character])
  end
  def self.start_native(s)
    p=@local
    return false unless p && BS2Progress.safe_map? && $game_map.map_id==s[:map]
    event=$game_map.events[s[:event]]
    unless event && BS2CoopEventInteraction.event_kind(event,s[:map],s[:event])==:battle && simple_page?(event.instance_variable_get(:@list),s[:troop]) && ($game_player.x-event.x).abs+($game_player.y-event.y).abs<=2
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
    @running=true;p[:started]=true;p[:base_bag_rev]=s[:bag_rev];p[:base_char_rev]=s[:char_rev]
    BattleManager.setup(s[:troop],true,true)
    SceneManager.call(Scene_Battle)
    log('SOLO_NATIVE_START',s[:id],s[:map],s[:troop],$game_party.leader.id)
    true
  rescue StandardError=>e;@running=false;log('SOLO_NATIVE_START_ERROR',e.class,e.message);false;end
  def self.native_end(result)
    return unless @running && @local
    @running=false;@local[:result]=result;log('SOLO_NATIVE_END',result)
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
    return unless s && s[:role]==2 && BS2Progress.saving_blocked? && $game_party && BS2Progress.safe_map?
    p=@local
    if !p
      command('cancel',[s[:id]]) if ['requested','active'].include?(s[:phase])
      return
    end
    if s[:phase]=='idle'
      if s[:last_id]>p[:last_id] || rejected?(p[:req]) || Time.now-p[:time]>25
        if p[:started]
          if s[:outcome]=='applied'
            b=BS2CoopGuestInventory.read_state;c=BS2CoopGuestCharacter.read_state
            return unless b && c && b[:revision]>p[:base_bag_rev] && c[:revision]>p[:base_char_rev]
          end
          return unless guest_restore
          $game_self_switches[[p[:map],p[:event],'D']]=true if s[:outcome]=='applied' && p[:result]==0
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
        if rejected?(p[:finish_req]);p[:cancel_req]=command('cancel',[s[:id]]) unless p[:cancel_req]
        else;finish_native(s);end
      end
    end
  rescue StandardError=>e;log('SOLO_GUEST_ERROR',e.class,e.message);end
end
if defined?(Game_Event)
  class Game_Event
    alias_method :bs2_solo_orig_start,:start
    def start(*args,&block)
      return if BS2CoopSolo.host_event_blocked?(self) || BS2CoopSolo.guest_event?(self)
      bs2_solo_orig_start(*args,&block)
    end
  end
end
if defined?(Scene_Base)
  class Scene_Base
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
      r=bs2_solo_map(*args,&block);@bs2_solo_map_ticks=(@bs2_solo_map_ticks||0)+1
      BS2CoopSolo.guest_tick(BS2CoopSolo.state) if @bs2_solo_map_ticks%6==1 && SceneManager.scene_is?(Scene_Map)
      r
    end
  end
end
if defined?(BattleManager) && BattleManager.respond_to?(:battle_end)
  class << BattleManager
    alias_method :bs2_solo_orig_end,:battle_end
    def battle_end(result,*args,&block)
      r=bs2_solo_orig_end(result,*args,&block);BS2CoopSolo.native_end(result);r
    end
  end
end
BS2CoopSolo.log('HOOK installed')
