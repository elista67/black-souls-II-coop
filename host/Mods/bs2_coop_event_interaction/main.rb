# encoding: UTF-8
# Only reviewed original battle, pure dialogue, and simple story events.
# Private full compatibility candidate; only the verified local launcher
# sets these identity markers. Server and actual native rules also bind them.
module BS2BuildProfile
  PROFILE=ENV['BS2_COOP_BUILD_PROFILE'] || 'legacy_17'
  raise 'unrecognized cooperative build profile' unless ['legacy_17','full_1_4'].include?(PROFILE)
  if PROFILE=='full_1_4'
    raise 'full cooperative profile identity unavailable' unless ENV['BS2_COOP_BUILD_ARCHIVE_SHA']=='eab89a58fa33853c4f14c72d89bb4608ed2b34905fc7f687ba8562ef236b29a9' &&
      ENV['BS2_COOP_BUILD_ORIGINAL_SHA']=='ed833c944fa3868c17182b6f88ac95b3fe2702ff6aaa4ad4918b6b2946122f61'
  end
  def self.full?;PROFILE=='full_1_4';end
  def self.tier_event_id;full? ? 37 : 8;end
end
module BS2CoopEventInteraction
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  RULES={[29,24]=>[177],[37,8]=>[65,66,67,68,69,70],[37,31]=>[65,66,67,68,69,70],[37,32]=>[65,66,67,68,69,70],[37,33]=>[65,66,67,68,69,70],[37,34]=>[65,66,67,68,69,70],[37,35]=>[65,66,67,68,69,70],[37,36]=>[65,66,67,68,69,70],[37,38]=>[65,66,67,68,69,70],[37,39]=>[65,66,67,68,69,70],[37,40]=>[65,66,67,68,69,70],[37,42]=>[65,66,67,68,69,70],[37,43]=>[65,66,67,68,69,70],[37,44]=>[65,66,67,68,69,70],[37,45]=>[65,66,67,68,69,70],[37,46]=>[65,66,67,68,69,70],[37,48]=>[65,66,67,68,69,70],[37,49]=>[65,66,67,68,69,70],[37,50]=>[65,66,67,68,69,70],[37,51]=>[65,66,67,68,69,70],[37,52]=>[65,66,67,68,69,70],[47,7]=>[129],[51,13]=>[1],[51,14]=>[1],[51,15]=>[3],[51,16]=>[4],[53,15]=>[8],[53,16]=>[8],[53,17]=>[8],[53,19]=>[4],[53,20]=>[8],[53,21]=>[8]}
  RULES[[37,BS2BuildProfile.tier_event_id]]=RULES.delete([37,8]) if BS2BuildProfile.full?
  DIALOGUES=[[1,9],[1,11],[1,12],[1,13],[1,14],[1,15],[1,30],[29,11],[29,23],[37,75],[47,20],[51,4],[51,5],[51,57],[51,70],[51,71],[51,72],[51,74],[51,75],[51,79],[51,95],[52,31],[52,32],[52,33],[52,34],[52,36],[52,48],[52,49],[53,2],[53,34],[53,41],[53,42],[53,43],[53,44],[53,46],[53,47],[53,48],[53,49],[53,50],[53,52],[53,53],[53,54],[53,55],[53,56],[54,5],[55,5],[101,17],[101,19],[101,20],[101,31]]
  # Map 53 first pages choose text by host switch 15; no writes or transfers.
  CONDITIONAL_DIALOGUES={[53,46]=>1,[53,47]=>1,[53,48]=>1,[53,49]=>1,[53,52]=>1,[53,53]=>3,[53,54]=>1,[53,56]=>1}
  TOUCHES=[[51,93],[51,94]]
  PICKUPS={[29,19]=>[[127,101,1],[126,9,1],[126,27,9],[126,28,9],[126,29,1]],[37,55]=>[[128,47,1],[128,26,1],[127,156,1]],[37,56]=>[[126,11,1]],[37,58]=>[[126,26,1]],[37,59]=>[[126,18,1]],[37,60]=>[[126,39,1]],[37,61]=>[[126,49,1]],[37,62]=>[[126,3,3]],[37,63]=>[[126,47,1]],[37,64]=>[[126,26,1]],[37,65]=>[[126,19,1]],[37,66]=>[[126,11,1]],[37,67]=>[[126,40,1]],[37,69]=>[[128,40,1]],[37,70]=>[[126,40,1]],[37,72]=>[[126,11,1]],[37,73]=>[[126,5,1]],[37,74]=>[[126,23,1]],[47,12]=>[[126,11,1]],[47,13]=>[[126,42,1]],[47,14]=>[[126,31,1]],[47,15]=>[[126,13,1]],[47,16]=>[[126,32,1]],[51,61]=>[[126,3,1]],[51,62]=>[[126,32,1]],[51,63]=>[[126,30,1]],[51,64]=>[[126,30,1]],[51,65]=>[[126,9,1]],[52,27]=>[[126,3,1]],[53,22]=>[[126,32,1]],[53,23]=>[[126,9,1]],[53,24]=>[[126,53,1],[126,56,1]],[53,25]=>[[126,5,1]],[53,26]=>[[126,18,5]],[53,27]=>[[126,37,1]],[53,28]=>[[126,11,1]],[53,29]=>[[126,3,1]],[53,57]=>[[126,15,1]],[53,59]=>[[126,46,1]],[53,60]=>[[128,43,1]]}
  QUEST_PAGES={[1,6]=>[[1,[250,101,401,123,0],[[123,['A',0]]]],[1,[250,101,401,123,0],[[123,['B',0]]]]],[101,5]=>[[0,[101,401,401,401,101,401,401,401,101,401,401,401,101,401,401,121,0],[[121,[51,51,0]]]]],[101,9]=>[[0,[101,401,401,101,401,401,401,401,101,401,401,401,121,0],[[121,[174,174,0]]]],[0,[101,401,401,401,101,401,401,401,101,401,401,101,401,401,401,123,0],[[123,['A',0]]]]],[101,15]=>[[0,[101,401,401,401,101,401,401,102,402,101,401,401,0,402,101,401,401,0,404,101,401,401,401,401,221,121,121,121,222,0],[[121,[501,501,1]],[121,[502,502,0]],[121,[174,174,0]]]]]}
  PICKUP_POSITIONS={[29,19]=>[1,8],[37,55]=>[60,40],[37,56]=>[55,61],[37,58]=>[16,59],[37,59]=>[12,57],[37,60]=>[21,39],[37,61]=>[42,40],[37,62]=>[10,24],[37,63]=>[25,29],[37,64]=>[45,25],[37,65]=>[62,26],[37,66]=>[34,25],[37,67]=>[56,11],[37,69]=>[38,8],[37,70]=>[15,8],[37,72]=>[9,10],[37,73]=>[22,8],[37,74]=>[7,33],[47,12]=>[21,4],[47,13]=>[21,16],[47,14]=>[2,5],[47,15]=>[1,17],[47,16]=>[7,23],[51,61]=>[16,44],[51,62]=>[22,44],[51,63]=>[15,17],[51,64]=>[5,31],[51,65]=>[23,25],[52,27]=>[16,37],[53,22]=>[5,68],[53,23]=>[43,70],[53,24]=>[51,49],[53,25]=>[49,69],[53,26]=>[22,46],[53,27]=>[26,53],[53,28]=>[31,65],[53,29]=>[22,56],[53,57]=>[53,24],[53,59]=>[28,59],[53,60]=>[27,53]}
  STAGED_QUEST_PAGES={[51,95]=>[[0,[121,241,250,101,401,101,401,401,401,102,402,101,401,250,101,401,401,101,401,401,401,212,205,505,505,505,505,505,505,505,505,505,505,505,230,121,0,404,121,0],[[121,[7,7,0]],[121,[108,108,0]],[121,[7,7,1]]]]],[51,96]=>[[1,[205,505,505,212,121,0],[[121,[109,109,0]]]]],[51,97]=>[[1,[205,505,505,212,121,0],[[121,[109,109,0]]]]]}
  QUEST_PAGES.merge!(STAGED_QUEST_PAGES)
  QUEST_PAGES[[1,6]] << [1,[250,101,401,250,230,205,505,505,505,505,505,505,505,505,505,505,230,251,250,121,224,0],[[121,[27,27,0]]]]
  QUEST_PAGES[[1,6]] << [1,[250,101,401,0],[]]
  QUEST_PAGES[[101,16]]=[
    [0,[123,0],[[123,['A',0]]]],[0,[123,0],[[123,['B',0]]]],[0,[123,0],[[123,['C',0]]]],[0,[123,0],[[123,['D',0]]]],
    [0,[128,128,121,0],[[121,[506,506,0]]]]
  ]
  QUEST_PAGES[[51,95]] = QUEST_PAGES[[51,95]] + [
    [0,[121,241,250,101,401,401,101,401,102,402,128,0,402,126,0,402,126,0,402,126,0,404,102,402,126,0,402,126,0,404,123,121,0],[[121,[7,7,0]],[123,['A',0]],[121,[7,7,1]]]],
    [0,[121,241,250,101,401,102,402,0,404,121,0],[[121,[7,7,0]],[121,[7,7,1]]]]
  ]
  BONFIRE53_EVENT=[53,13]
  BONFIRE53_ACTIVATION_CODES=[123,250,224,101,401,401,121,0]
  def self.bonfire53_source(e)
    source=e && e.instance_variable_get(:@event)
    return nil unless source && source.id==13 && source.pages.length==2 &&
      [source.x,source.y]==[50,51]
    source
  rescue StandardError
    nil
  end
  def self.bonfire53_native_page(e,index)
    source=bonfire53_source(e)
    source && e.instance_variable_get(:@page).equal?(source.pages[index])
  end
  def self.bonfire53_activation_page?(e,list,trigger)
    source=bonfire53_source(e)
    return false unless defined?(BS2Progress) && BS2Progress.class_ready? && source && [e.x,e.y]==[50,51] &&
      !e.instance_variable_get(:@erased) && bonfire53_native_page(e,0) &&
      trigger==0 && list.equal?(source.pages[0].list) &&
      !$game_self_switches[[53,13,'A']]
    source.pages.each_with_index do |page,i|
      c=page.condition
      return false unless page.trigger==0 && page.priority_type==1 &&
        page.move_type==0 && !page.through && !c.switch1_valid && !c.switch2_valid &&
        !c.variable_valid && !c.item_valid && !c.actor_valid &&
        (i==0 ? !c.self_switch_valid : (c.self_switch_valid && c.self_switch_ch=='A'))
    end
    rest=source.pages[1].list
    return false unless rest.map{|cmd|[cmd.code,cmd.indent,cmd.parameters]}==[[117,0,[1]],[0,0,[]]]
    return false unless list.map{|cmd|[cmd.code,cmd.indent]}==BONFIRE53_ACTIVATION_CODES.map{|code|[code,0]}
    a=list[2].parameters;b=list[1].parameters;c=list[3].parameters
    return false unless list[0].parameters==['A',0] && a.length==3 && a[0].is_a?(Color) && a[1..-1]==[30,false] &&
      b.length==1 && b[0].is_a?(RPG::SE) && b[0].volume==80 && b[0].pitch==100 &&
      c.length==4 && c[0].is_a?(String) && c[1..-1]==[0,1,1]
    [4,5].all?{|i|v=list[i].parameters;v.length==1 && v[0].is_a?(String)} &&
      list[6].parameters==[129,129,0] && list[7].parameters==[]
  rescue StandardError
    false
  end
  def self.bonfire53_private_rest?
    return false unless $game_map && $game_map.map_id==53
    interpreter=$game_map.interpreter
    return false unless interpreter && interpreter.running? &&
      interpreter.instance_variable_get(:@event_id)==13
    source=bonfire53_source($game_map.events[13])
    source && interpreter.instance_variable_get(:@list).equal?(source.pages[1].list)
  rescue StandardError
    false
  end
  def self.bonfire53_guard_start?(e)
    role=map51_reward_context?
    return false unless role
    return false if bonfire53_native_page(e,1)
    exact=bonfire53_activation_page?(e,e.instance_variable_get(:@list),e.instance_variable_get(:@trigger))
    if role==2
      request(e.id) if exact && guest_enabled?
      return true
    end
    !exact
  rescue StandardError
    !!role
  end
  BONFIRE37_EVENT=[37,18]
  BONFIRE37_ACTIVATION_CODES=[123,250,224,101,401,401,121,0]
  def self.bonfire37_source(e)
    source=e && e.instance_variable_get(:@event)
    return nil unless source && source.id==18 && source.pages.length==2 &&
      [source.x,source.y]==[23,16]
    source
  rescue StandardError
    nil
  end
  def self.bonfire37_native_page(e,index)
    source=bonfire37_source(e)
    source && e.instance_variable_get(:@page).equal?(source.pages[index])
  end
  def self.bonfire37_activation_page?(e,list,trigger)
    source=bonfire37_source(e)
    return false unless defined?(BS2Progress) && BS2Progress.class_ready? && source && [e.x,e.y]==[23,16] &&
      !e.instance_variable_get(:@erased) && bonfire37_native_page(e,0) &&
      trigger==0 && list.equal?(source.pages[0].list) &&
      !$game_self_switches[[37,18,'A']]
    source.pages.each_with_index do |page,i|
      c=page.condition
      return false unless page.trigger==0 && page.priority_type==1 &&
        page.move_type==0 && !page.through && !c.switch1_valid && !c.switch2_valid &&
        !c.variable_valid && !c.item_valid && !c.actor_valid &&
        (i==0 ? !c.self_switch_valid : (c.self_switch_valid && c.self_switch_ch=='A'))
    end
    rest=source.pages[1].list
    return false unless rest.map{|cmd|[cmd.code,cmd.indent,cmd.parameters]}==[[117,0,[1]],[0,0,[]]]
    return false unless list.map{|cmd|[cmd.code,cmd.indent]}==BONFIRE37_ACTIVATION_CODES.map{|code|[code,0]}
    a=list[2].parameters;b=list[1].parameters;c=list[3].parameters
    return false unless list[0].parameters==['A',0] && a.length==3 && a[0].is_a?(Color) && a[1..-1]==[30,false] &&
      b.length==1 && b[0].is_a?(RPG::SE) && b[0].volume==80 && b[0].pitch==100 &&
      c.length==4 && c[0].is_a?(String) && c[1..-1]==[0,1,1]
    [4,5].all?{|i|v=list[i].parameters;v.length==1 && v[0].is_a?(String)} &&
      list[6].parameters==[141,141,0] && list[7].parameters==[]
  rescue StandardError
    false
  end
  def self.bonfire37_private_rest?
    return false unless $game_map && $game_map.map_id==37
    interpreter=$game_map.interpreter
    return false unless interpreter && interpreter.running? &&
      interpreter.instance_variable_get(:@event_id)==18
    source=bonfire37_source($game_map.events[18])
    source && interpreter.instance_variable_get(:@list).equal?(source.pages[1].list)
  rescue StandardError
    false
  end
  def self.bonfire37_guard_start?(e)
    role=map51_reward_context?
    return false unless role
    return false if bonfire37_native_page(e,1)
    exact=bonfire37_activation_page?(e,e.instance_variable_get(:@list),e.instance_variable_get(:@trigger))
    if role==2
      request(e.id) if exact && guest_enabled?
      return true
    end
    !exact
  rescue StandardError
    !!role
  end
  BONFIRE_EVENT=[29,15]
  BONFIRE_ACTIVATION_CODES=[123,224,250,101,401,401,0]
  def self.bonfire_source(e)
    source=e && e.instance_variable_get(:@event)
    return nil unless source && source.id==15 && source.pages.length==2 &&
      [source.x,source.y]==[14,8]
    source
  rescue StandardError
    nil
  end
  def self.bonfire_native_page(e,index)
    source=bonfire_source(e)
    source && e.instance_variable_get(:@page).equal?(source.pages[index])
  end
  def self.bonfire_activation_page?(e,list,trigger)
    source=bonfire_source(e)
    return false unless defined?(BS2Progress) && BS2Progress.class_ready? && source && [e.x,e.y]==[14,8] &&
      !e.instance_variable_get(:@erased) && bonfire_native_page(e,0) &&
      trigger==0 && list.equal?(source.pages[0].list) &&
      !$game_self_switches[[29,15,'A']]
    source.pages.each_with_index do |page,i|
      c=page.condition
      return false unless page.trigger==0 && page.priority_type==1 &&
        page.move_type==0 && !page.through && !c.switch1_valid && !c.switch2_valid &&
        !c.variable_valid && !c.item_valid && !c.actor_valid &&
        (i==0 ? !c.self_switch_valid : (c.self_switch_valid && c.self_switch_ch=='A'))
    end
    rest=source.pages[1].list
    return false unless rest.map{|cmd|[cmd.code,cmd.indent,cmd.parameters]}==[[117,0,[1]],[0,0,[]]]
    return false unless list.map{|cmd|[cmd.code,cmd.indent]}==BONFIRE_ACTIVATION_CODES.map{|code|[code,0]}
    a=list[1].parameters;b=list[2].parameters;c=list[3].parameters
    return false unless list[0].parameters==['A',0] && a.length==3 && a[0].is_a?(Color) && a[1..-1]==[30,false] &&
      b.length==1 && b[0].is_a?(RPG::SE) && b[0].volume==80 && b[0].pitch==100 &&
      c.length==4 && c[0].is_a?(String) && c[1..-1]==[0,1,1]
    [4,5].all?{|i|v=list[i].parameters;v.length==1 && v[0].is_a?(String)} && list[6].parameters==[]
  rescue StandardError
    false
  end
  # The root map interpreter retains the exact p1 list while executing its
  # child common event. Never infer private rest from the current page alone.
  def self.bonfire_private_rest?
    return bonfire53_private_rest? if $game_map && $game_map.map_id==53
    return bonfire37_private_rest? if $game_map && $game_map.map_id==37
    return false unless $game_map && $game_map.map_id==29
    interpreter=$game_map.interpreter
    return false unless interpreter && interpreter.running? &&
      interpreter.instance_variable_get(:@event_id)==15
    source=bonfire_source($game_map.events[15])
    source && interpreter.instance_variable_get(:@list).equal?(source.pages[1].list)
  rescue StandardError
    false
  end
  def self.bonfire_guard_start?(e)
    return bonfire53_guard_start?(e) if $game_map && e && [$game_map.map_id,e.id]==BONFIRE53_EVENT
    return bonfire37_guard_start?(e) if $game_map && e && [$game_map.map_id,e.id]==BONFIRE37_EVENT
    return false unless $game_map && e && [$game_map.map_id,e.id]==BONFIRE_EVENT
    role=map51_reward_context?
    return false unless role # ordinary native game untouched
    return false if bonfire_native_page(e,1) # personal rest is always local
    exact=bonfire_activation_page?(e,e.instance_variable_get(:@list),e.instance_variable_get(:@trigger))
    if role==2
      request(e.id) if exact && guest_enabled?
      return true # no direct native guest activation, even stale role file
    end
    !exact # fail closed for altered native activation
  rescue StandardError
    !!role
  end
  STAGED_NPC_FADE=[[42,[200]],[15,[3]],[42,[150]],[15,[3]],[42,[100]],[15,[3]],[42,[50]],[15,[3]],[42,[0]],[39,[]],[37,[]],[0,[]]]
  STAGED_NPC_REVEAL=[[42,[255]],[40,[]],[0,[]]]
  ALL_KEYS=(RULES.keys+DIALOGUES+TOUCHES+PICKUPS.keys+QUEST_PAGES.keys+[BONFIRE_EVENT,BONFIRE37_EVENT,BONFIRE53_EVENT]).uniq
  @pending=nil;@last_intent=nil;@counter=0
  @wait_battle_until=nil;@story_until=nil;@request_baseline=0
  def self.log(*v)
    File.open(File.join(ROOT,'interaction.log'),'ab'){|f|f.puts(v.join(' '))}
  rescue StandardError
    nil
  end
  def self.read_file(name,magic)
    p=File.join(IPC,name)
    return nil if Time.now-File.mtime(p)>2
    raw=File.open(p,'rb'){|f|f.read(4097)}
    return nil unless raw && raw.bytesize<=4096 && raw[-1,1]=="\n"
    rows=raw.split("\n");h=rows.shift.to_s.split("\t")
    return nil unless h[0]==magic && h[1]=='online' && ['1','2'].include?(h[2])
    [h,rows]
  rescue IOError,SystemCallError
    nil
  end
  def self.state
    d=read_file('event-status.tsv','BS2EVENT1')
    return nil unless d
    h,rows=d
    result={:role=>h[2].to_i,:targets=>[]}
    rows.each do |line|
      a=line.split("\t")
      if a[0]=='T' && a.length==5 && a[1..-1].all?{|v|v=~/\A[0-9]{1,6}\z/}
        target=a[1..-1].map{|v|v.to_i}
        result[:targets]<<target
        result[:target]||=target
      elsif a[0]=='P' && a.length==4 && a[1..-1].all?{|v|v=~/\A[0-9]{1,16}\z/}
        result[:intent]=a[1..-1].map{|v|v.to_i}
      elsif a[0]=='R' && a.length==3 && a[1]=~/\A[0-9]{1,16}\z/ && ['0','1'].include?(a[2])
        result[:result]=[a[1].to_i,a[2]=='1']
      end
    end
    result
  end
  def self.safe_map?
    $game_map && $game_player && $game_message && $game_self_switches && $game_switches &&
      !$game_map.interpreter.running? && !$game_message.busy? && !$game_player.transfer?
  end
  def self.pickup_list?(list,map,id)
    expected=PICKUPS[[map,id]]
    return false unless expected && list && list.length==expected.length+2
    return false unless list[0].code==123 && list[0].parameters==['A',0] && list[-1].code==0
    expected.each_with_index.all? do |row,i|
      code,item,count=row
      cmd=list[i+1]
      params=[item,0,0,count]
      params<<false if code!=126
      cmd.code==code && cmd.parameters==params
    end
  end
  def self.pickup_item(code,id)
    case code
    when 126 then $data_items[id]
    when 127 then $data_weapons[id]
    when 128 then $data_armors[id]
    end
  end
  def self.pickup_ready?(map,id)
    return false if defined?(BS2CoopSolo) && BS2CoopSolo.host_locked?
    return false unless defined?(BS2CoopGuestInventory) && BS2CoopGuestInventory.ready?
    bag=BS2CoopGuestInventory.export
    return false unless bag
    rows=PICKUPS[[map,id]]
    return false unless rows && rows.all?{|code,item,n| pickup_item(code,item)}
    rows.each do |code,item,n|
      kind={126=>:item,127=>:weapon,128=>:armor}[code]
      bag[kind][item]=[bag[kind][item].to_i+n,999999].min
    end
    BS2CoopGuestInventory.valid?(bag)
  end
  # Validate the original static event without transferring the host or
  # executing a remote interpreter. Only reviewed unconditional pickup pages.
  def self.pickup_definition(map,id)
    pos=PICKUP_POSITIONS[[map,id]]
    return nil unless pos
    source=load_data(sprintf('Data/Map%03d.rvdata2',map))
    event=source.events[id]
    return nil unless event && [event.x,event.y]==pos && event.pages.length==2
    page,spent=event.pages
    c=page.condition;d=spent.condition
    return nil if [c.switch1_valid,c.switch2_valid,c.variable_valid,c.self_switch_valid,c.item_valid,c.actor_valid].any?
    return nil if [d.switch1_valid,d.switch2_valid,d.variable_valid,d.item_valid,d.actor_valid].any?
    return nil unless d.self_switch_valid && d.self_switch_ch=='A' && spent.list.map{|cmd|cmd.code}==[0]
    return nil unless page.trigger==0 && page.move_type==3 && page.move_route.list.map{|cmd|cmd.code}==[15,17,15,18,15,19,15,16,0]
    pickup_list?(page.list,map,id) ? event : nil
  rescue StandardError=>e
    log('REMOTE_PICKUP_DEFINITION_ERROR',map,id,e.class,e.message)
    nil
  end
  def self.remote_pickup_ready(map,id)
    return nil unless safe_map? && $game_map.map_id!=map && !$game_self_switches[[map,id,'A']] && pickup_ready?(map,id)
    pickup_definition(map,id)
  end
  def self.grant_remote_pickup(map,id)
    event=remote_pickup_ready(map,id)
    return false unless event && peer_near?(map,event)
    # The host owns both bags and the world flag. Commit them in the same
    # engine tick and restore both bags if an original gain raises.
    inventory=BS2CoopGuestInventory
    old_host=inventory.party_bag;old_guest=inventory.export
    key=[map,id,'A']
    begin
      PICKUPS[[map,id]].each do |code,item_id,count|
        $game_party.gain_item(pickup_item(code,item_id),count,false)
        raise 'guest pickup gain failed' unless share_pickup_reward(map,id,code,item_id,count)
      end
      $game_self_switches[key]=true
      log('REMOTE_PICKUP_GRANTED',map,id)
      true
    rescue StandardError=>e
      inventory.apply_party(old_host);inventory.import_checkpoint(old_guest)
      $game_self_switches[key]=false
      log('REMOTE_PICKUP_ROLLBACK',map,id,e.class,e.message)
      false
    end
  end
  def self.host_pickup?(list,map,id)
    data=defined?(BS2Progress) ? BS2Progress.read_state : nil
    data && data[:role]==1 && pickup_list?(list,map,id) && !$game_self_switches[[map,id,'A']]
  end
  def self.host_blocks_pickup?(event)
    return false unless $game_map && event
    map=$game_map.map_id;id=event.id
    host_pickup?(event.instance_variable_get(:@list),map,id) && !pickup_ready?(map,id)
  end
  def self.share_pickup_reward(map,id,code,item_id,count)
    return false unless defined?(BS2CoopGuestInventory) && BS2CoopGuestInventory.ready?
    item=pickup_item(code,item_id)
    return false unless item
    BS2CoopGuestInventory.with_bag{$game_party.gain_item(item,count,false)}
    log('SHARED_PICKUP_REWARD',map,id,code,item_id,count)
    true
  end
  # Full 1.4 only: reviewed numeric shapes, not a blanket dialogue rule.
  # Full 1.4 M51/e33 is a local native transfer, not a shared quest.
  # The engine must perform its original move/fade/transfer/s29 operations.
  FULL_LOCAL_M51_E33=[51,33].freeze
  FULL_LOCAL_M51_E33_CODES=[250,205,505,505,505,505,505,505,205,505,250,221,205,505,505,201,121,222,0].freeze
  def self.full_m51_e33_route?(list,index,target,skippable,rows)
    args=list[index].parameters
    return false unless args.length==2 && args[0]==target && args[1].is_a?(RPG::MoveRoute)
    route=args[1]
    return false unless route.repeat==false && route.skippable==skippable && route.wait==true &&
      route.list.map{|cmd|[cmd.code,cmd.parameters]}==rows
    rows[0...-1].each_with_index.all? do |row,i|
      embedded=list[index+i+1].parameters
      embedded.length==1 && embedded[0].is_a?(RPG::MoveCommand) && [embedded[0].code,embedded[0].parameters]==row
    end
  end
  def self.full_m51_e33_page?(e)
    return false unless BS2BuildProfile.full? && $game_map && $game_map.map_id==51 && e && e.id==33
    source=e.instance_variable_get(:@event);page=e.instance_variable_get(:@page);list=e.instance_variable_get(:@list)
    return false unless source && source.id==33 && [source.x,source.y]==[17,6] && [e.x,e.y]==[17,6] && source.pages.length==1 &&
      page && page.equal?(source.pages[0]) && list && list.equal?(page.list) && e.instance_variable_get(:@trigger)==1 &&
      !e.instance_variable_get(:@erased) && page.trigger==1 && page.priority_type==1 && page.move_type==0 && page.through==false
    c=page.condition
    return false unless c && ![c.switch1_valid,c.switch2_valid,c.variable_valid,c.self_switch_valid,c.item_valid,c.actor_valid].any?
    return false unless list.map{|cmd|cmd.code}==FULL_LOCAL_M51_E33_CODES && list.all?{|cmd|cmd.indent==0}
    sounds_ok=[0,10].all? do |i|
      args=list[i].parameters
      args.length==1 && args[0].is_a?(RPG::SE) && args[0].name.is_a?(String) && args[0].volume==80 && args[0].pitch==100
    end
    return false unless sounds_ok
    return false unless full_m51_e33_route?(list,1,0,false,[[17,[]],[15,[3]],[18,[]],[15,[3]],[19,[]],[37,[]],[0,[]]]) &&
      full_m51_e33_route?(list,8,-1,true,[[12,[]],[0,[]]]) &&
      full_m51_e33_route?(list,12,0,false,[[16,[]],[38,[]],[0,[]]])
    return list[15].parameters==[0,52,18,39,8,2] && list[16].parameters==[29,29,0] &&
      [11,17,18].all?{|i|list[i].parameters.empty?}
  rescue StandardError
    false
  end
  def self.full_m51_e33_guard_start?(e)
    # Guard only this exact full-origin tuple. The legacy profile is untouched.
    guarded=BS2BuildProfile.full? && $game_map && e && [$game_map.map_id,e.id]==FULL_LOCAL_M51_E33
    return false unless guarded
    !full_m51_e33_page?(e)
  rescue StandardError
    !!guarded
  end
  FULL_DEFERRED_STORY=[[51,95],[101,5],[101,9]].freeze
  FULL_PURE_DIALOGUES={[53,2]=>[5,29,19],[101,31]=>[17,24,nil]}.freeze
  FULL_TRANSITION_CODES=[101,401,401,401,101,401,401,102,402,101,401,401,0,402,101,401,401,401,0,404,101,401,401,401,401,221,121,121,121,222,0].freeze
  def self.full_page_shape?(page,priority,switch_id)
    return false unless page && page.move_type==0 && page.priority_type==priority && page.trigger==0 && !page.through
    c=page.condition
    return false unless c && ![c.switch2_valid,c.variable_valid,c.self_switch_valid,c.item_valid,c.actor_valid].any?
    switch_id ? c.switch1_valid && c.switch1_id==switch_id : !c.switch1_valid
  end
  def self.full_original_page?(e,id,xy,count,list,trigger,priority,switch_id)
    source=e.instance_variable_get(:@event)
    page=e.instance_variable_get(:@page)
    return false unless source && source.id==id && e.id==id && [source.x,source.y]==xy && [e.x,e.y]==xy && source.pages.length==count
    return false unless trigger==0 && page.equal?(source.pages[0]) && list.equal?(page.list) && list.equal?(e.instance_variable_get(:@list))
    full_page_shape?(page,priority,switch_id)
  end
  def self.full_story_text_params?(cmd,shape)
    args=cmd.parameters
    case cmd.code
    when 101
      args.length==4 && args[0].is_a?(String) && args[1,3]==shape
    when 401
      args.length==1 && args[0].is_a?(String)
    else
      true
    end
  end
  def self.full_pure_dialogue_page?(e,map,id,list,trigger)
    row=FULL_PURE_DIALOGUES[[map,id]]
    return false unless row && full_original_page?(e,id,row[0,2],1,list,trigger,0,row[2])
    return false if row[2] && !$game_switches[row[2]]
    list.map{|cmd|[cmd.code,cmd.indent]}==[[101,0],[401,0],[401,0],[0,0]] &&
      list[-1].parameters==[] && list.all?{|cmd|full_story_text_params?(cmd,[0,1,1])}
  rescue StandardError
    false
  end
  def self.full_map101_transition_page?(e,map,id,list,trigger)
    return false unless map==101 && id==15 && full_original_page?(e,id,[21,12],2,list,trigger,1,501)
    spent=e.instance_variable_get(:@event).pages[1]
    return false unless full_page_shape?(spent,0,502) && spent.list.length==1 &&
      spent.list[0].code==0 && spent.list[0].indent==0 && spent.list[0].parameters==[]
    return false unless $game_switches[501] && !$game_switches[502] && $game_variables[11]>=10
    return false unless list.map{|cmd|cmd.code}==FULL_TRANSITION_CODES &&
      list.map{|cmd|cmd.indent}==([0]*9+[1]*4+[0]+[1]*5+[0]*12)
    choice=list[7].parameters
    return false unless choice.length==2 && choice[0].is_a?(Array) && choice[0].length==2 && choice[0].all?{|v|v.is_a?(String)} && choice[1]==2
    return false unless [8,13].each_with_index.all?{|i,branch|list[i].parameters.length==2 && list[i].parameters[0]==branch && list[i].parameters[1]==choice[0][branch]}
    return false unless [12,18,19,25,29,30].all?{|i|list[i].parameters==[]}
    return false unless [26,27,28].map{|i|list[i].parameters}==[[501,501,1],[502,502,0],[174,174,0]]
    list.all?{|cmd|full_story_text_params?(cmd,[0,0,2])}
  rescue StandardError
    false
  end
  def self.quest_page?(list,map,id,trigger)
    pages=QUEST_PAGES[[map,id]]
    return false unless pages && list
    codes=list.map{|c|c.code}
    flags=list.select{|c|[121,123].include?(c.code)}.map{|c|[c.code,c.parameters]}
    pages.any?{|t,expected,expected_flags|t==trigger && codes==expected && flags==expected_flags}
  end
  # Map101 event16 has four irreversible native self-switch stages, then
  # an exact two-item one-time reward and a spent page. It is not a generic
  # pickup; do not broaden to off-map execution or partial reward pages.
  STAGED_REWARD_EVENT=[101,16]
  STAGED_REWARD_CHANNELS=['A','B','C','D']
  STAGED_REWARD_ARMORS=[87,88]
  def self.staged_reward_conditions?(page,index)
    c=page.condition
    return false if [c.switch2_valid,c.variable_valid,c.item_valid,c.actor_valid].any?
    if index==0
      !c.switch1_valid && !c.self_switch_valid
    elsif index<=4
      !c.switch1_valid && c.self_switch_valid && c.self_switch_ch==STAGED_REWARD_CHANNELS[index-1]
    else
      c.switch1_valid && c.switch1_id==506 && !c.self_switch_valid
    end
  end
  def self.staged_reward_definition?(event)
    return false unless event && event.id==16 && [event.x,event.y]==[30,29] && event.pages.length==6
    event.pages.each_with_index.all? do |page,index|
      next false unless page.trigger==0 && page.priority_type==(index==5 ? 0 : 1) &&
        page.move_type==0 && !page.through && page.move_route.list.map{|c|[c.code,c.parameters]}==[[0,[]]] &&
        staged_reward_conditions?(page,index)
      expected=if index<4
        [[123,[STAGED_REWARD_CHANNELS[index],0]],[0,[]]]
      elsif index==4
        [[128,[87,0,0,1,false]],[128,[88,0,0,1,false]],[121,[506,506,0]],[0,[]]]
      else
        [[0,[]]]
      end
      page.list.all?{|c|c.indent==0} && page.list.map{|c|[c.code,c.parameters]}==expected
    end
  rescue StandardError
    false
  end
  def self.staged_reward_stage(e)
    return nil unless e && !e.instance_variable_get(:@erased) && [e.x,e.y]==[30,29] && !$game_switches[506]
    source=e.instance_variable_get(:@event)
    return nil unless staged_reward_definition?(source)
    flags=STAGED_REWARD_CHANNELS.map{|ch|!!$game_self_switches[[101,16,ch]]}
    stage=flags.take_while{|v|v}.length
    return nil unless flags==([true]*stage+[false]*(4-stage))
    page=e.instance_variable_get(:@page)
    list=e.instance_variable_get(:@list)
    return nil unless page.equal?(source.pages[stage]) && list.equal?(page.list) &&
      e.instance_variable_get(:@trigger)==0
    stage
  rescue StandardError
    nil
  end
  def self.staged_reward_expected(bag)
    inventory=BS2CoopGuestInventory
    result=inventory.canonical(bag)
    STAGED_REWARD_ARMORS.each do |id|
      item=$data_armors[id]
      return nil unless item
      count=result[:armor][id].to_i
      return nil unless count<$game_party.max_item_number(item)
      result[:armor][id]=count+1
    end
    inventory.valid?(result) ? result : nil
  end
  def self.staged_reward_plan(event)
    return nil unless safe_map? && staged_reward_stage(event)==4
    return nil if defined?(BS2CoopSolo) && BS2CoopSolo.host_locked?
    progress=defined?(BS2Progress) ? BS2Progress.read_state : nil
    return nil unless progress && progress[:role]==1 && defined?(BS2CoopGuestInventory)
    inventory=BS2CoopGuestInventory
    return nil unless inventory.ready? && inventory.instance_variable_get(:@depth)==0 &&
      !inventory.instance_variable_get(:@pending)
    state=inventory.read_state
    old_host=inventory.party_bag;old_guest=inventory.export
    return nil unless state && state[:role]==1 && state[:bag] && inventory.canonical(old_guest)==state[:bag]
    expected_host=staged_reward_expected(old_host)
    expected_guest=inventory.with_bag{staged_reward_expected(old_guest)}
    return nil unless expected_host && expected_guest
    [inventory,old_host,old_guest,expected_host,expected_guest]
  rescue StandardError
    nil
  end
  def self.grant_staged_reward(event)
    plan=staged_reward_plan(event)
    return false unless plan
    inventory,old_host,old_guest,expected_host,expected_guest=plan
    begin
      STAGED_REWARD_ARMORS.each{|id|$game_party.gain_item($data_armors[id],1,false)}
      inventory.with_bag{STAGED_REWARD_ARMORS.each{|id|$game_party.gain_item($data_armors[id],1,false)}}
      raise 'staged reward verification failed' unless inventory.canonical(inventory.party_bag)==expected_host &&
        inventory.canonical(inventory.export)==expected_guest
      # Mark spent only after both native inventory gains are verified.
      $game_switches[506]=true
      log('STAGED_REWARD_GRANTED',101,16,87,88)
      true
    rescue StandardError=>e
      inventory.apply_party(old_host)
      inventory.import_checkpoint(old_guest)
      $game_switches[506]=false
      log('STAGED_REWARD_ROLLBACK',101,16,e.class)
      false
    end
  end
  def self.staged_reward_handle_start(event)
    return false unless $game_map && event && [$game_map.map_id,event.id]==STAGED_REWARD_EVENT
    progress=defined?(BS2Progress) ? BS2Progress.read_state : nil
    @staged_reward_host=true if progress && progress[:role]==1
    # In a connected guest that has not enabled mirroring yet, never allow a
    # local award. Once a host has connected, a stale bridge cannot bypass it.
    return true if progress && progress[:role]==2
    return false unless @staged_reward_host
    return true unless progress && progress[:role]==1
    stage=staged_reward_stage(event)
    return true if stage.nil?
    return false if stage<4
    grant_staged_reward(event)
    true
  end
  # Map 101's two native choice branches converge on the same narrative
  # transition. Do not execute a modified page, choice structure or stale gate.
  def self.map101_transition_page?(e,map,id,list,trigger)
    return full_map101_transition_page?(e,map,id,list,trigger) if BS2BuildProfile.full?
    return false unless map==101 && id==15 && quest_page?(list,map,id,trigger)
    c=e.instance_variable_get(:@page).condition
    return false unless c.switch1_valid && c.switch1_id==501 &&
      ![c.switch2_valid,c.variable_valid,c.self_switch_valid,c.item_valid,c.actor_valid].any?
    return false unless $game_switches[501] && !$game_switches[502] && $game_variables[11]>=10
    return false unless list.map{|cmd|cmd.indent}==([0]*9+[1]*4+[0]+[1]*4+[0]*12)
    choice=list[7].parameters
    return false unless choice.length==2 && choice[0].is_a?(Array) && choice[0].length==2 && choice[1]==2
    return false unless list[8].parameters.length==2 && list[8].parameters[0]==0 &&
      list[13].parameters.length==2 && list[13].parameters[0]==1
    return false unless [12,17,18,24,28,29].all?{|i|list[i].parameters.empty?}
    true
  rescue StandardError
    false
  end
  # Staged quest pages are intentionally stricter than the legacy allowlist:
  # matching codes alone would admit changed route targets or script commands.

  # Exact Map51/e95 choice reward. Original ChoiceEX merges adjacent
  # menu blocks into ONE six-option window; only its selected native
  # branch is buffered until the one-shot self switch.
  # Guest never executes this private native grant path.
  MAP51_REWARD_EVENT=[51,95]
  MAP51_REWARD_CHOICES={10=>[128,79],13=>[126,47],16=>[126,18],19=>[126,23],24=>[126,20],27=>[126,49]}
  MAP51_REWARD_BRANCHES={9=>[10,0],12=>[13,1],15=>[16,2],18=>[19,3],23=>[24,0],26=>[27,1]}
  MAP51_REWARD_CODES=[121,241,250,101,401,401,101,401,102,402,128,0,402,126,0,402,126,0,402,126,0,404,102,402,126,0,402,126,0,404,123,121,0]
  MAP51_REMINDER_CODES=[121,241,250,101,401,102,402,0,404,121,0]
  def self.map51_reward_native_p3?(e)
    source=e && e.instance_variable_get(:@event)
    source && source.pages.length>=4 && e.instance_variable_get(:@page).equal?(source.pages[3])
  rescue StandardError
    false
  end
  def self.map51_reward_stage(e)
    source=e && e.instance_variable_get(:@event);page=e && e.instance_variable_get(:@page)
    return nil unless source && source.id==95 && source.pages.length==8 && [source.x,source.y]==[29,59] &&
      [e.x,e.y]==[29,59] && !e.instance_variable_get(:@erased) && page &&
      e.instance_variable_get(:@list).equal?(page.list) && e.instance_variable_get(:@trigger)==0
    expected=[[:s1,107],[:s1,15,:s2,107],[:s1,108],[:s1,109],[:ss,'A'],
      [:s1,15,:s2,109],[:v,11,1],[:s1,14]]
    source.pages.each_with_index do |candidate,i|
      c=candidate.condition
      return nil unless candidate.trigger==0 && candidate.move_type==0 && !candidate.through &&
        candidate.priority_type==([2,6,7].include?(i) ? 0 : 1)
      return nil if c.actor_valid || c.item_valid
      flags=[]
      flags+=[:s1,c.switch1_id] if c.switch1_valid
      flags+=[:s2,c.switch2_id] if c.switch2_valid
      flags+=[:v,c.variable_id,c.variable_value] if c.variable_valid
      flags+=[:ss,c.self_switch_ch] if c.self_switch_valid
      return nil unless flags==expected[i]
    end
    stage=if $game_switches[14]
      7
    elsif $game_variables[11]>=1
      6
    elsif $game_switches[15] && $game_switches[109]
      5
    elsif $game_self_switches[[51,95,'A']]
      4
    elsif $game_switches[109]
      3
    elsif $game_switches[108]
      2
    elsif $game_switches[15] && $game_switches[107]
      1
    elsif $game_switches[107]
      0
    end
    stage && page.equal?(source.pages[stage]) ? stage : nil
  rescue StandardError
    nil
  end
  def self.map51_reward_choice?(e,list,trigger,stage)
    return false if BS2BuildProfile.full? # Full ChoiceEX/reward not yet native-qualified.
    return false unless [3,4].include?(stage) && map51_reward_stage(e)==stage &&
      trigger==0 && list.equal?(e.instance_variable_get(:@list))
    reward=stage==3
    expected=reward ? MAP51_REWARD_CODES : MAP51_REMINDER_CODES
    indent1=reward ? [10,11,13,14,16,17,19,20,24,25,27,28] : [7]
    return false unless list.map{|cmd|[cmd.code,cmd.indent]}==
      expected.each_with_index.map{|code,i|[code,indent1.include?(i) ? 1 : 0]}
    return false unless list[0].parameters==[7,7,0] &&
      list[-2].parameters==[7,7,1] && list[-1].parameters==[]
    audio_ok=[[1,RPG::BGM],[2,RPG::SE]].all? do |i,kind|
      a=list[i].parameters
      a.length==1 && a[0].is_a?(kind) && a[0].volume==100 && a[0].pitch==100
    end
    return false unless audio_ok
    # Compare only numeric metadata/presentation shape, never original text.
    text_ok=list.all? do |cmd|
      a=cmd.parameters
      if cmd.code==101
        a.length==4 && a[0].is_a?(String) && a[1..-1]==[0,0,2]
      elsif cmd.code==401
        a.length==1 && a[0].is_a?(String)
      elsif [0,404].include?(cmd.code)
        a.empty?
      else
        true
      end
    end
    return false unless text_ok
    menus=reward ? [[8,4,0],[22,2,0]] : [[5,1,3]]
    menus_ok=menus.all? do |i,n,cancel|
      a=list[i].parameters
      a.length==2 && a[0].is_a?(Array) && a[0].length==n &&
        a[0].all?{|v|v.is_a?(String) && v !~ /\s*(?:if|en)\([^\)]+\)/i} && a[1]==cancel
    end
    return false unless menus_ok
    branches=reward ? [[9,0],[12,1],[15,2],[18,3],[23,0],[26,1]] : [[6,0]]
    branches_ok=branches.all? do |i,value|
      a=list[i].parameters
      menu=reward ? (i<22 ? 8 : 22) : 5
      a.length==2 && a[0]==value && a[1].is_a?(String) && a[1]==list[menu].parameters[0][value]
    end
    return false unless branches_ok
    return true unless reward
    return false unless list[30].parameters==['A',0]
    MAP51_REWARD_CHOICES.all? do |i,row|
      code,id=row
      args=[id,0,0,1]
      args<<false if code==128
      list[i].code==code && list[i].parameters==args
    end
  rescue StandardError
    false
  end
  def self.map51_reward_expected(bag,choices)
    inventory=BS2CoopGuestInventory
    result=inventory.canonical(bag)
    choices.each do |code,id|
      kind=code==128 ? :armor : :item
      item=pickup_item(code,id)
      return nil unless item
      n=result[kind][id].to_i
      return nil unless n<$game_party.max_item_number(item)
      result[kind][id]=n+1
    end
    inventory.valid?(result) ? result : nil
  rescue StandardError
    nil
  end
  def self.map51_reward_plan(e,during_interpreter=false)
    return nil unless (during_interpreter || safe_map?) && $game_map.map_id==51 &&
      map51_reward_choice?(e,e.instance_variable_get(:@list),0,3) && peer_near?(51,e)
    return nil if defined?(BS2CoopSolo) && BS2CoopSolo.host_locked?
    progress=defined?(BS2Progress) ? BS2Progress.read_state : nil
    return nil unless progress && progress[:role]==1 && progress[:values]['ss.51.95.A']==false &&
      !BS2Progress.instance_variable_get(:@disabled) && !BS2Progress.instance_variable_get(:@pending) &&
      defined?(BS2CoopGuestInventory)
    inventory=BS2CoopGuestInventory
    return nil unless inventory.ready? && inventory.instance_variable_get(:@depth)==0 &&
      !inventory.instance_variable_get(:@pending)
    state=inventory.read_state
    old_host=inventory.canonical(inventory.party_bag);old_guest=inventory.canonical(inventory.export)
    return nil unless state && state[:role]==1 && state[:bag] && state[:bag]==old_guest &&
      inventory.valid?(old_host) && inventory.valid?(old_guest)
    # All choices must reference real native items; only selected capacity
    # is checked at commit. A saturated unselected item must not block a menu.
    choices=MAP51_REWARD_CHOICES.values
    return nil unless choices.all?{|code,id|pickup_item(code,id)}
    {:list=>e.instance_variable_get(:@list),:host=>old_host,:guest=>old_guest,
      :revision=>state[:revision],:selected=>nil,:choice=>nil,:failed=>false,:committed=>false}
  rescue StandardError
    nil
  end
  def self.map51_reward_context?
    # Official portable_session host/guest launch sets these scoped markers;
    # fail closed even if the first bridge report is missing/stale at startup.
    return 2 if ENV['BS2_COOP_AUTO_JOIN']=='1'
    directory=ENV['BS2_COOP_CHECKPOINT_DIR']
    return 1 if directory && !directory.empty?
    data=defined?(BS2Progress) ? BS2Progress.read_state : nil
    @map51_reward_role=data[:role] if data && [1,2].include?(data[:role])
    @map51_reward_role
  end
  def self.map51_reward_guard_start?(e)
    return false unless $game_map && e && [$game_map.map_id,e.id]==MAP51_REWARD_EVENT &&
      map51_reward_native_p3?(e)
    role=map51_reward_context?
    return false unless role # Preserve untouched native play before any co-op session.
    if role==2
      progress=defined?(BS2Progress) ? BS2Progress.read_state : nil
      status=state
      return true unless guest_enabled? && progress && progress[:role]==2 && status && status[:role]==2
      return false # The normal guest request path handles enabled clients.
    end
    plan=map51_reward_plan(e)
    log('MAP51_REWARD_NOT_READY') unless plan
    !plan
  rescue StandardError
    !!role
  end
  # Native command402 deletes its matched @branch entry before executing
  # the selected item command. Capture only that exact matching native
  # branch before forwarding to the unmodified command402.
  def self.map51_reward_match_branch(context,index,args,branch)
    return false unless context && !context[:failed] && !context[:committed]
    return true if branch.nil? || branch!=args[0] # ordinary unselected branch
    row=MAP51_REWARD_BRANCHES[index]
    unless row && row[1]==branch && args.length==2 && args[1].is_a?(String) &&
      context[:selected].nil?
      context[:failed]=true
      return false
    end
    context[:selected]=row[0]
    true
  end
  def self.map51_reward_record(context,index,code,args)
    return false unless context && !context[:failed] && !context[:committed]
    row=MAP51_REWARD_CHOICES[index]
    expected=row ? [row[1],0,0,1] : []
    expected<<false if code==128
    unless row && context[:selected]==index && context[:choice].nil? && row[0]==code && args==expected
      context[:failed]=true
      return false
    end
    context[:choice]=row.dup
    true
  end
  def self.map51_reward_commit(context,index,args)
    return false unless context && !context[:failed] && !context[:committed] &&
      index==30 && args==['A',0] && context[:choice] &&
      MAP51_REWARD_CHOICES[context[:selected]]==context[:choice]
    event=$game_map.events[95] if $game_map && $game_map.map_id==51
    plan=map51_reward_plan(event,true) if event
    return false unless plan && plan[:list].equal?(context[:list]) &&
      plan[:revision]==context[:revision] && plan[:host]==context[:host] && plan[:guest]==context[:guest]
    inventory=BS2CoopGuestInventory
    old_host=plan[:host];old_guest=plan[:guest]
    selected=[context[:choice]]
    expected_host=map51_reward_expected(old_host,selected)
    expected_guest=inventory.with_bag{map51_reward_expected(old_guest,selected)}
    return false unless expected_host && expected_guest
    begin
      code,id=context[:choice]
      $game_party.gain_item(pickup_item(code,id),1,false)
      inventory.with_bag{$game_party.gain_item(pickup_item(code,id),1,false)}
      raise 'map51 choice reward mismatch' unless inventory.canonical(inventory.party_bag)==expected_host &&
        inventory.canonical(inventory.export)==expected_guest
      $game_self_switches[[51,95,'A']]=true
      context[:committed]=true
      log('MAP51_REWARD_COMMITTED',code,id)
      true
    rescue StandardError=>e
      inventory.apply_party(old_host);inventory.import_checkpoint(old_guest)
      $game_self_switches[[51,95,'A']]=false
      log('MAP51_REWARD_ROLLBACK',e.class)
      false
    end
  end
  def self.staged_quest_page?(e,map,id,list,trigger)
    return false unless quest_page?(list,map,id,trigger)
    page=e.instance_variable_get(:@page)
    c=page.condition
    first=id==95
    prerequisite=first ? 107 : 108
    return false unless c.switch1_valid && c.switch1_id==prerequisite &&
      ![c.switch2_valid,c.variable_valid,c.self_switch_valid,c.item_valid,c.actor_valid].any?
    return false unless $game_switches[prerequisite] && !$game_switches[109]
    # Later active pages supersede these early stages, even if refresh is pending.
    return false if $game_switches[14] || $game_variables[11]>=1
    return false if first && ($game_switches[108] || $game_switches[15] || $game_self_switches[[map,id,'A']])
    route_index=first ? 22 : 0
    expected=first ? STAGED_NPC_FADE : STAGED_NPC_REVEAL
    parameters=list[route_index].parameters
    return false unless parameters.length==2 && parameters[0]==59
    route=parameters[1]
    return false unless route && !route.repeat && !route.skippable && route.wait &&
      route.list.map{|cmd|[cmd.code,cmd.parameters]}==expected
    expected[0...-1].each_with_index do |row,i|
      embedded=list[route_index+i+1].parameters
      return false unless embedded.length==1 && embedded[0] &&
        [embedded[0].code,embedded[0].parameters]==row
    end
    return false unless list[first ? 21 : 3].parameters==[59,31,false]
    if first
      return false unless list.map{|cmd|cmd.indent}==([0]*11+[1]*26+[0]*3)
      choice=list[9].parameters
      return false unless choice.length==2 && choice[0].is_a?(Array) && choice[0].length==1 && choice[1]==0
      return false unless list[10].parameters.length==2 && list[10].parameters[0]==0
      return false unless list[34].parameters==[10]
    else
      return false unless list.all?{|cmd|cmd.indent==0}
    end
    true
  rescue StandardError
    false
  end
  def self.conditional_dialogue_page?(e,map,id,list,trigger)
    lines=CONDITIONAL_DIALOGUES[[map,id]]
    return false unless lines && trigger==0 && list
    page=e.instance_variable_get(:@page)
    source=e.instance_variable_get(:@event)
    return false unless page && source && source.pages.length==2 && page.move_type==0 && page.priority_type==1 && !page.through
    c=page.condition
    return false if [c.switch2_valid,c.variable_valid,c.self_switch_valid,c.item_valid,c.actor_valid].any?
    later=!!$game_switches[14]
    if later
      return false unless page.equal?(source.pages[1]) && c.switch1_valid && c.switch1_id==14
      return list.map{|cmd|[cmd.code,cmd.indent]}==[[101,0],[401,0],[0,0]] && list[-1].parameters==[]
    end
    return false unless page.equal?(source.pages[0]) && !c.switch1_valid
    arm=[[108,1],[101,1]]+[[401,1]]*lines+[[0,1]]
    expected=[[111,0]]+arm+[[411,0]]+arm+[[412,0],[0,0]]
    return false unless list.map{|cmd|[cmd.code,cmd.indent]}==expected && list[0].parameters==[0,15,0]
    list.all?{|cmd| ![0,411,412].include?(cmd.code) || cmd.parameters==[]}
  rescue StandardError
    false
  end
  # Early m37 NPC dialogue: original temporary presentation flag only.
  # Map1/e6: only the reviewed shared stages can be proxied. The
  # highest native condition wins; private routes remain excluded. Verify
  # the active page AND list identity to reject stale pre-refresh pages.
  def self.map1_e6_stage(e)
    source=e.instance_variable_get(:@event)
    page=e.instance_variable_get(:@page)
    list=e.instance_variable_get(:@list)
    return nil unless source && source.id==6 && [source.x,source.y]==[20,53] &&
      [e.x,e.y]==[20,53] && !e.instance_variable_get(:@erased) && source.pages.length==7 &&
      e.instance_variable_get(:@trigger)==1 && page && list.equal?(page.list)
    expected=[[],[:self,'A'],[:self,'B'],[:switch,27],[:item,68],[:item,47],[:self,'C']]
    source.pages.each_with_index do |candidate,index|
      c=candidate.condition
      return nil unless candidate.trigger==1 && candidate.priority_type==1 && candidate.move_type==0 && !candidate.through
      return nil if [c.switch2_valid,c.variable_valid,c.actor_valid].any?
      flags=[]
      flags+=[:switch,c.switch1_id] if c.switch1_valid
      flags+=[:self,c.self_switch_ch] if c.self_switch_valid
      flags+=[:item,c.item_id] if c.item_valid
      return nil unless flags==expected[index]
    end
    return nil unless $game_party && $data_items && $data_items[47] && $data_items[68]
    stage=if $game_self_switches[[1,6,'C']]
      6
    elsif $game_party.has_item?($data_items[47])
      5
    elsif $game_party.has_item?($data_items[68])
      4
    elsif $game_switches[27]
      3
    elsif $game_self_switches[[1,6,'B']]
      2
    elsif $game_self_switches[[1,6,'A']]
      1
    else
      0
    end
    page.equal?(source.pages[stage]) ? stage : nil
  rescue StandardError
    nil
  end
  # Map1/e6 page2's only movement is the original event8 (never player).
  # Verify the hidden later pages too: the guest receives only s27, never
  # executes the host NPC route. No graphic names or game text are copied.
  def self.map1_e8_actor_ready?
    return false unless $game_map && $game_map.map_id==1 && !$game_switches[27] && !$game_switches[515]
    npc=$game_map.events[8]
    return false unless npc && !npc.instance_variable_get(:@erased) && [npc.x,npc.y]==[23,45]
    source=npc.instance_variable_get(:@event)
    page=npc.instance_variable_get(:@page)
    return false unless source && source.id==8 && [source.x,source.y]==[23,45] && source.pages.length==3 && page.equal?(source.pages[0])
    return false unless npc.instance_variable_get(:@list).equal?(page.list) && npc.instance_variable_get(:@trigger)==0 &&
      npc.instance_variable_get(:@priority_type)==1 && npc.instance_variable_get(:@through)==true && npc.instance_variable_get(:@move_type)==0
    return false if npc.moving? || npc.jumping? || npc.instance_variable_get(:@move_route_forcing)
    source.pages.each_with_index do |p,i|
      c=p.condition
      return false if [c.switch2_valid,c.variable_valid,c.self_switch_valid,c.item_valid,c.actor_valid].any?
      return false unless (i==0 ? !c.switch1_valid : (c.switch1_valid && c.switch1_id==(i==1 ? 27 : 515)))
      return false unless p.trigger==0 && p.move_type==0 && p.priority_type==(i==0 ? 1 : 0) && p.through==(i==0) &&
        p.move_speed==(i==0 ? 5 : 3) && p.move_frequency==(i==0 ? 5 : 3) && p.direction_fix==(i==0) &&
        p.walk_anime==(i!=0) && !p.step_anime && p.list.map{|cmd|[cmd.code,cmd.indent,cmd.parameters]}==[[0,0,[]]] &&
        p.move_route.repeat && !p.move_route.skippable && !p.move_route.wait &&
        p.move_route.list.map{|cmd|[cmd.code,cmd.parameters]}==[[0,[]]]
      g=p.graphic
      return false unless g && g.tile_id==0 && g.direction==2 && g.character_name.is_a?(String)
      return false unless (i==0 ? (!g.character_name.empty? && g.character_index==6 && g.pattern==1) :
        (g.character_name.empty? && g.character_index==0 && g.pattern==0))
    end
    npc.instance_variable_get(:@tile_id)==0 && npc.instance_variable_get(:@character_name)==page.graphic.character_name
  rescue StandardError
    false
  end
  def self.map1_e6_stage2_page?(e,list,trigger)
    return false unless map1_e6_stage(e)==2 && quest_page?(list,1,6,trigger) &&
      $game_self_switches[[1,6,'A']] && $game_self_switches[[1,6,'B']] && map1_e8_actor_ready?
    return false unless list.map{|cmd|[cmd.code,cmd.indent]}==[250,101,401,250,230,205,505,505,505,505,505,505,505,505,505,505,230,251,250,121,224,0].map{|code|[code,0]}
    return false unless list.equal?(e.instance_variable_get(:@list)) && list[-1].parameters==[]
    return false unless list[1].parameters==['',0,1,2] && list[2].parameters.length==1 && list[2].parameters[0].is_a?(String)
    audio_ok=[[0,100],[3,115],[18,100]].all? do |i,pitch|
      args=list[i].parameters
      args.length==1 && args[0].is_a?(RPG::SE) && args[0].volume==80 && args[0].pitch==pitch
    end
    return false unless audio_ok
    return false unless list[4].parameters==[1] && list[16].parameters==[1] && list[17].parameters==[] && list[19].parameters==[27,27,0]
    args=list[5].parameters
    return false unless args.length==2 && args[0]==8 && args[1].is_a?(RPG::MoveRoute)
    route=args[1]
    return false unless !route.repeat && !route.skippable && route.wait && route.list.length==11 &&
      route.list.all?{|cmd|cmd.is_a?(RPG::MoveCommand)} && route.list.map{|cmd|[cmd.code,cmd.parameters]}==([[1,[]]]*10+[[0,[]]])
    embedded_ok=list[6,10].all? do |cmd|
      par=cmd.parameters
      par.length==1 && par[0].is_a?(RPG::MoveCommand) && par[0].code==1 && par[0].parameters==[]
    end
    return false unless embedded_ok
    flash=list[20].parameters
    flash.length==3 && flash[0].is_a?(Color) && [flash[0].red,flash[0].green,flash[0].blue,flash[0].alpha]==[255,0,0,204] && flash[1..-1]==[30,true]
  rescue StandardError
    false
  end
  def self.map1_e6_shared_page?(e,list,trigger)
    stage=map1_e6_stage(e)
    return map1_e6_stage2_page?(e,list,trigger) if stage==2
    return false unless [0,1,3].include?(stage) && quest_page?(list,1,6,trigger)
    codes=stage==3 ? [250,101,401,0] : [250,101,401,123,0]
    return false unless list.map{|cmd|[cmd.code,cmd.indent]}==codes.map{|code|[code,0]}
    return false unless list.equal?(e.instance_variable_get(:@list)) && list[-1].parameters==[]
    audio=list[0].parameters
    return false unless audio.length==1 && audio[0].is_a?(RPG::SE) && audio[0].volume==80 && audio[0].pitch==100
    text=list[1].parameters
    return false unless text.length==4 && text[0].is_a?(String) && text[1..-1]==[0,1,2]
    body=list[2].parameters
    return false unless body.length==1 && body[0].is_a?(String)
    stage==3 || list[3].parameters==[stage==0 ? 'A' : 'B',0]
  rescue StandardError
    false
  end
  def self.map37_intro_page?(e,list,trigger)
    source=e.instance_variable_get(:@event)
    page=e.instance_variable_get(:@page)
    return false unless source && source.pages.length==4 && page.equal?(source.pages[0]) &&
      trigger==0 && page.move_type==0 && page.priority_type==1 && !page.through
    c=page.condition
    return false unless c.switch1_valid && c.switch1_id==107 &&
      ![c.switch2_valid,c.variable_valid,c.self_switch_valid,c.item_valid,c.actor_valid].any?
    return false unless $game_switches[107] && ![7,15,197,14].any?{|id|$game_switches[id]}
    return false unless list.map{|cmd|[cmd.code,cmd.indent]}==[121,241,250,101,401,401,401,121,0].map{|code|[code,0]}
    return false unless list[0].parameters==[7,7,0] && list[7].parameters==[7,7,1] && list[-1].parameters==[]
    [[1,RPG::BGM],[2,RPG::SE]].all? do |index,kind|
      args=list[index].parameters
      args.length==1 && args[0].is_a?(kind) && args[0].volume==100 && args[0].pitch==100
    end
  rescue StandardError
    false
  end
  def self.event_kind(e,map,id)
    return nil unless e && !e.instance_variable_get(:@erased) && e.instance_variable_get(:@page)
    list=e.instance_variable_get(:@list)
    return nil unless list
    trigger=e.instance_variable_get(:@trigger)
    if BS2BuildProfile.full?
      return nil if [map,id]==FULL_LOCAL_M51_E33 # local engine only, never proxy
      return nil if FULL_DEFERRED_STORY.include?([map,id])
      if FULL_PURE_DIALOGUES.has_key?([map,id])
        return full_pure_dialogue_page?(e,map,id,list,trigger) ? :dialogue : nil
      end
      if [map,id]==[101,15]
        return full_map101_transition_page?(e,map,id,list,trigger) ? :quest : nil
      end
    end
    if [map,id]==BONFIRE53_EVENT
      return bonfire53_activation_page?(e,list,trigger) ? :quest : nil
    end
    if [map,id]==BONFIRE37_EVENT
      return bonfire37_activation_page?(e,list,trigger) ? :quest : nil
    end
    if [map,id]==BONFIRE_EVENT
      return bonfire_activation_page?(e,list,trigger) ? :quest : nil
    end
    if [map,id]==STAGED_REWARD_EVENT
      stage=staged_reward_stage(e)
      return stage==4 ? :staged_reward : (stage.nil? ? nil : :quest)
    end
    # Full e8 is a different native NPC: never treat it as migrated combat.
    if BS2BuildProfile.full? && map==37 && id==BS2BuildProfile.tier_event_id
      return nil unless defined?(BS2CoopSolo) && [1,2].include?(BS2CoopSolo.reviewed_full_active_tier(e,id))
    end
    troops=RULES[[map,id]]
    if troops && trigger==2 && !$game_self_switches[[map,id,'D']] &&
      list.any?{|c|c.code==301 && c.parameters[0]==0 && troops.include?(c.parameters[1])}
      return :battle
    end
    if trigger==0 && !$game_self_switches[[map,id,'A']] && pickup_list?(list,map,id)
      return :pickup
    end
    if [map,id]==MAP51_REWARD_EVENT
      stage=map51_reward_stage(e)
      if [3,4].include?(stage)
        return nil unless map51_reward_choice?(e,list,trigger,stage)
        return stage==3 ? :choice_reward : :choice_reminder
      end
      return nil if map51_reward_native_p3?(e)
    end
    if STAGED_QUEST_PAGES.has_key?([map,id])
      return :quest if staged_quest_page?(e,map,id,list,trigger)
    elsif map==1 && id==6
      return map1_e6_shared_page?(e,list,trigger) ? :quest : nil
    elsif map==101 && id==15
      return :quest if map101_transition_page?(e,map,id,list,trigger)
    else
      return :quest if quest_page?(list,map,id,trigger)
    end
    if map==37 && id==75
      source=e.instance_variable_get(:@event)
      if source && e.instance_variable_get(:@page).equal?(source.pages[0])
        return map37_intro_page?(e,list,trigger) ? :dialogue : nil
      end
    end
    if CONDITIONAL_DIALOGUES.has_key?([map,id])
      return conditional_dialogue_page?(e,map,id,list,trigger) ? :dialogue : nil
    end
    codes=list.map{|c|c.code}
    if DIALOGUES.include?([map,id]) && trigger==0 && codes.include?(101) &&
      codes.all?{|v|[0,101,401,108,408,102,402,403,404].include?(v)}
      return :dialogue
    end
    if TOUCHES.include?([map,id]) && trigger==1 && !$game_switches[107] &&
      codes.all?{|v|[0,212,121].include?(v)} && list.any?{|c|c.code==121 && c.parameters==[107,107,0]}
      return :story
    end
    nil
  end
  def self.event_ready(map,id)
    return nil unless safe_map? && $game_map.map_id==map
    e=$game_map.events[id]
    kind=event_kind(e,map,id)
    return nil unless kind
    return nil if kind==:pickup && !pickup_ready?(map,id)
    return nil if kind==:staged_reward && !staged_reward_plan(e)
    return nil if kind==:choice_reward && !map51_reward_plan(e)
    return nil if e.respond_to?(:starting) && e.starting
    e
  end
  def self.report_all
    return unless safe_map?
    map=$game_map.map_id
    rows=[]
    ALL_KEYS.each do |m,id|
      next unless m==map
      e=event_ready(m,id)
      rows<<[id,e.x,e.y] if e
    end
    peer=peer_position
    px,py=(peer && peer[0]==map) ? peer[1,2] : [$game_player.x,$game_player.y]
    rows.sort_by!{|id,x,y|[(px-x).abs+(py-y).abs,id]}
    File.open(File.join(IPC,'event-report.tsv'),'wb') do |f|
      f.puts(['B',map].join("\t"))
      rows.first(32).each{|r|f.puts(r.join("\t"))}
    end
  rescue IOError,SystemCallError
    nil
  end
  def self.peer_position
    d=read_file('peers.tsv','BS2COOP1')
    return nil unless d && d[0][2]=='1'
    row=d[1].find{|s|s.split("\t")[0]=='2'}
    a=row.to_s.split("\t")
    return nil unless a.length==6 && a.all?{|v|v=~/\A[0-9]{1,16}\z/}
    [a[1].to_i,a[2].to_i,a[3].to_i]
  end
  def self.peer_near?(map,e)
    p=peer_position
    p && p[0]==map && (p[1]-e.x).abs+(p[2]-e.y).abs<=2
  end
  def self.guest_enabled?
    defined?(BS2Progress) && BS2Progress.saving_blocked?
  end
  def self.submit(kind,a,b,metadata)
    return false if @pending
    @counter+=1
    req='E'+Time.now.to_i.to_s+rand(1000000).to_s+@counter.to_s
    File.open(File.join(IPC,'event-command.tsv'),'wb'){|f|f.puts([req,kind,a,b].join("\t"))}
    @pending=[req,kind,Time.now,metadata]
    log('SEND',kind,a,b,req)
    true
  rescue IOError,SystemCallError
    false
  end
  def self.request(event_id=nil)
    return unless guest_enabled? && safe_map? && !@pending && !@wait_battle_until
    return if @story_until && Time.now<@story_until
    data=state
    return unless data && data[:role]==2
    t=event_id ? data[:targets].find{|v|v[0]==$game_map.map_id && v[1]==event_id} : data[:target]
    if !t && event_id && PICKUP_POSITIONS.has_key?([$game_map.map_id,event_id])
      event=$game_map.events[event_id]
      if event_kind(event,$game_map.map_id,event_id)==:pickup
        t=[$game_map.map_id,event_id,event.x,event.y]
      end
    end
    return if BS2BuildProfile.full? && t && [t[0],t[1]]==FULL_LOCAL_M51_E33 # stale F6 target must not proxy
    return unless t && t[0]==$game_map.map_id && ALL_KEYS.include?([t[0],t[1]])
    return unless ($game_player.x-t[2]).abs+($game_player.y-t[3]).abs<=2
    # F6 has no Game_Event#start hook: independently fail closed for
    # stale/private Map1/e6 pages before the intent can be submitted.
    if t[0]==1 && t[1]==6
      return unless event_kind($game_map.events[6],1,6)==:quest
    end
    if [t[0],t[1]]==BONFIRE_EVENT
      return unless event_kind($game_map.events[15],29,15)==:quest
    end
    if [t[0],t[1]]==BONFIRE53_EVENT
      return unless event_kind($game_map.events[13],53,13)==:quest
    end
    if [t[0],t[1]]==BONFIRE37_EVENT
      return unless event_kind($game_map.events[18],37,18)==:quest
    end
    kind=RULES.has_key?([t[0],t[1]]) ? :battle : :story
    @request_baseline=data[:result] ? data[:result][0] : 0
    submit('request',t[0],t[1],[t[0],t[1],kind])
  end
  def self.guest_intercepts?(event)
    reviewed=false
    return false unless guest_enabled? && $game_map && event
    m=$game_map.map_id;id=event.id
    return false if [m,id]==BONFIRE_EVENT # dedicated start guard, local p1
    return false if [m,id]==BONFIRE53_EVENT
    return false if [m,id]==BONFIRE37_EVENT
    if BS2BuildProfile.full? && [m,id]==[37,8]
      reviewed=true
      data=state
      return false if data && data[:role]==1
      log('GUEST_FULL_STORY_UNQUALIFIED',m,id)
      return true
    end
    return false unless ALL_KEYS.include?([m,id])
    reviewed=true if [m,id]==MAP51_REWARD_EVENT && map51_reward_native_p3?(event)
    data=state
    return false if data && data[:role]==1
    if BS2BuildProfile.full? && FULL_DEFERRED_STORY.include?([m,id])
      log('GUEST_FULL_STORY_UNQUALIFIED',m,id)
      return true
    end
    reviewed=true if BS2BuildProfile.full? && (FULL_PURE_DIALOGUES.has_key?([m,id]) || [m,id]==[101,15])
    # Fail closed for this known mixed private/shared event, even if a
    # later check raises; an arbitrary private command must not run.
    reviewed=true if m==1 && id==6
    # The host's current reviewed page is authoritative. A guest may have
    # different local story flags, so a host-published target takes priority.
    remote=data && data[:targets].any?{|v|v[0]==m && v[1]==id}
    local=event_kind(event,m,id)
    if m==1 && id==6 && local!=:quest
      log('GUEST_MAP1_E6_HOST_ONLY',m,id)
      return true
    end
    if [m,id]==MAP51_REWARD_EVENT && map51_reward_native_p3?(event) && local!=:choice_reward
      log('GUEST_MAP51_REWARD_STALE')
      return true
    end
    if CONDITIONAL_DIALOGUES.has_key?([m,id]) && !remote && !local
      log('GUEST_CONDITIONAL_DIALOGUE_HOST_ONLY',m,id)
      return true
    end
    if QUEST_PAGES.has_key?([m,id]) && !remote && !local
      log('GUEST_QUEST_HOST_ONLY',m,id)
      return true
    end
    return true if BS2BuildProfile.full? && FULL_PURE_DIALOGUES.has_key?([m,id]) && !remote && !local
    return false unless remote || local
    reviewed=true
    request(id)
    true
  rescue StandardError=>e
    log('INTERCEPT_ERROR',e.class,e.message)
    reviewed
  end
  def self.check_receipt
    return unless @pending
    req,kind,t,meta=@pending
    begin
      p=File.join(IPC,'event-receipt.tsv')
      raw=File.open(p,'rb'){|f|f.read(1025)}
      a=raw.to_s.split("\t")
      if a[0]==req && raw[-1,1]=="\n"
        @pending=nil
        ok=['changed','unchanged'].include?(a[1])
        log('RECEIPT',kind,a[1])
        if ok && kind=='request'
          if meta && meta[2]==:battle
            @wait_battle_until=Time.now+90;@wait_map=meta[0]
          else
            @story_until=Time.now+3
          end
        elsif ok && kind=='resolve' && meta && meta[1]
          map,id,etype=meta[2],meta[3],meta[4]
          if etype==:remote_pickup
            log('HOST_EVENT_ABORTED remote pickup revalidation',meta[0]) unless grant_remote_pickup(map,id)
            return
          end
          event=event_ready(map,id)
          guest_ok=etype!=:battle || (defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id)
          stage_ok=(map!=1 || id!=6) || (event && !meta[5].nil? && map1_e6_stage(event)==meta[5])
          if event && event_kind(event,map,id)==etype && peer_near?(map,event) && guest_ok && stage_ok
            if etype==:staged_reward
              if grant_staged_reward(event)
                log('HOST_EVENT_STARTED',map,id,meta[0],etype)
              else
                log('HOST_EVENT_ABORTED staged reward rollback',meta[0])
              end
              return
            end
            BS2CoopGuestSlot.prepare_guest_encounter(map,event.x,event.y,id) if etype==:battle && defined?(BS2CoopGuestSlot)
            event.start
            log('HOST_EVENT_STARTED',map,id,meta[0],etype)
          else
            log('HOST_EVENT_ABORTED revalidation',meta[0])
          end
        end
        return
      end
    rescue IOError,SystemCallError
    end
    if Time.now-t>5
      log('RECEIPT_TIMEOUT',kind);@pending=nil
    end
  end
  def self.tick
    return if (defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?) || (defined?(BS2CoopReverseHostJoin) && BS2CoopReverseHostJoin.busy?)
    return if defined?(BS2CoopHostDeath) && BS2CoopHostDeath.running?
    check_receipt
    d=state
    return unless d
    @map51_reward_role=d[:role]
    if d[:role]==1
      @staged_reward_host=true
      report_all
      p=d[:intent]
      if p && !@pending && p[0]!=@last_intent
        @last_intent=p[0]
        map,id=p[1],p[2]
        e=event_ready(map,id)
        etype=event_kind(e,map,id) if e
        if !e && $game_map.map_id!=map
          e=remote_pickup_ready(map,id)
          etype=:remote_pickup if e
        end
        accepted=!!(e && etype && peer_near?(map,e))
        if accepted && etype==:battle
          if defined?(BS2CoopGuestSlot)
            BS2CoopGuestSlot.spawn_guest unless BS2CoopGuestSlot.guest_id
            accepted=!!BS2CoopGuestSlot.guest_id
          else
            accepted=false
          end
        end
        stage=(accepted && map==1 && id==6) ? map1_e6_stage(e) : nil
        submit('resolve',p[0],accepted ? 1 : 0,[p[0],accepted,map,id,etype,stage])
      end
    elsif guest_enabled?
      outcome=d[:result]
      if outcome && outcome[0]>@request_baseline && !outcome[1]
        @wait_battle_until=nil;@story_until=nil
      end
      if @wait_battle_until
        if defined?(BS2CoopNativePreview) && BS2CoopNativePreview.snapshot && safe_map? && $game_map.map_id==@wait_map
          BS2CoopNativePreview.enter
          if BS2CoopNativePreview.active?
            @wait_battle_until=nil
            log('GUEST_BATTLE_AUTO_OPEN')
          end
        elsif Time.now>@wait_battle_until
          @wait_battle_until=nil;log('BATTLE_WAIT_EXPIRED')
        end
      end
    end
  rescue StandardError=>e
    log('TICK_ERROR',e.class,e.message)
  end
end
if defined?(Game_Event) && Game_Event.method_defined?(:start)
  class Game_Event
    alias_method :bs2_event_interact_orig_start,:start
    def start(*args,&block)
      return if BS2CoopEventInteraction.full_m51_e33_guard_start?(self)
      return if BS2CoopEventInteraction.host_blocks_pickup?(self)
      return if BS2CoopEventInteraction.bonfire_guard_start?(self)
      return if BS2CoopEventInteraction.map51_reward_guard_start?(self)
      return if BS2CoopEventInteraction.guest_intercepts?(self)
      return if BS2CoopEventInteraction.staged_reward_handle_start(self)
      bs2_event_interact_orig_start(*args,&block)
    end
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update)
  class Scene_Map
    alias_method :bs2_event_interact_orig_update,:update
    def update(*args,&block)
      result=bs2_event_interact_orig_update(*args,&block)
      t=(@bs2_event_interact_ticks||0)+1
      @bs2_event_interact_ticks=t
      BS2CoopEventInteraction.request if Input.trigger?(:F6) && !(defined?(BS2CoopMapSignals) && BS2CoopMapSignals.capture_key?)
      BS2CoopEventInteraction.tick if t%12==1
      result
    end
  end
end
BS2CoopEventInteraction.log('HOOK installed')

# Preserve original event commands and only mirror gains inside the verified one-time pickup.
if defined?(Game_Interpreter) && Game_Interpreter.method_defined?(:setup)
  class Game_Interpreter
    alias_method :bs2_pickup_orig_setup,:setup
    def setup(list,event_id=0,*args,&block)
      result=bs2_pickup_orig_setup(list,event_id,*args,&block)
      @bs2_pickup=nil;@bs2_pickup_done={}
      @bs2_map51_choice_guard=false;@bs2_map51_choice=nil
      if [@map_id,@event_id]==BS2CoopEventInteraction::MAP51_REWARD_EVENT && $game_map &&
        (event=$game_map.events[95]) && BS2CoopEventInteraction.map51_reward_context?
        source=event.instance_variable_get(:@event)
        actual_reward_list=source && source.pages.length>=4 && list.equal?(source.pages[3].list)
        if actual_reward_list || BS2CoopEventInteraction.map51_reward_native_p3?(event)
          @bs2_map51_choice_guard=true
          @bs2_map51_choice=BS2CoopEventInteraction.map51_reward_plan(event,true) if
            BS2CoopEventInteraction.map51_reward_context? == 1 && actual_reward_list &&
            list.equal?(event.instance_variable_get(:@list))
        end
      end
      if BS2CoopEventInteraction.host_pickup?(list,@map_id,@event_id) && BS2CoopEventInteraction.pickup_ready?(@map_id,@event_id)
        @bs2_pickup=BS2CoopEventInteraction::PICKUPS[[@map_id,@event_id]]
      end
      result
    end
    if method_defined?(:command_402)
      alias_method :bs2_map51_orig_402,:command_402
      def command_402(*args,&block)
        if @bs2_map51_choice_guard
          BS2CoopEventInteraction.map51_reward_match_branch(@bs2_map51_choice,@index,@params,@branch && @branch[@indent])
        end
        bs2_map51_orig_402(*args,&block)
      end
    end
    if method_defined?(:command_123)
      alias_method :bs2_map51_orig_123,:command_123
      def command_123(*args,&block)
        if @bs2_map51_choice_guard
          ok=BS2CoopEventInteraction.map51_reward_commit(@bs2_map51_choice,@index,@params)
          BS2CoopEventInteraction.log('MAP51_REWARD_ABORTED') unless ok
          return true
        end
        bs2_map51_orig_123(*args,&block)
      end
    end
    [126,127,128].each do |code|
      method=("command_"+code.to_s).to_sym
      if method_defined?(method)
        original=("bs2_pickup_orig_"+code.to_s).to_sym
        alias_method original,method
        define_method(method) do |*args,&block|
          if @bs2_map51_choice_guard
            BS2CoopEventInteraction.map51_reward_record(@bs2_map51_choice,@index,code,@params)
            return true
          end
          result=send(original,*args,&block)
          row=@bs2_pickup && @index>=1 ? @bs2_pickup[@index-1] : nil
          if row && row[0]==code && !@bs2_pickup_done[@index]
            @bs2_pickup_done[@index]=BS2CoopEventInteraction.share_pickup_reward(@map_id,@event_id,*row)
          end
          result
        end
      end
    end
  end
end
