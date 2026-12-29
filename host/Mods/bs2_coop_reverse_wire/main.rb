# encoding: UTF-8
# Experimental reverse host IPC reader/controller.
if ENV['BS2_REVERSE_JOIN_PRIVATE']=='1'
module BS2CoopReverseWire
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  PHASES=['unavailable','available','watching','offered','escrowed','permitted','joined','settlement_required','committed','retired','escape_committed','escape_retired','owner_escape_reserved','owner_departed','owner_rejoin_permitted','held','ended','idle']
  def self.active_preview_phase?(phase)
    phase=='joined' || (ENV['BS2_REVERSE_OWNER_ESCAPE_PRIVATE']=='1' && ['owner_escape_reserved','owner_departed','owner_rejoin_permitted'].include?(phase))
  end
  def self.detached_phase?(phase)
    ENV['BS2_REVERSE_OWNER_ESCAPE_PRIVATE']=='1' && ['owner_departed','owner_rejoin_permitted'].include?(phase)
  end
  def self.input_phase?(phase)
    phase=='joined' || (ENV['BS2_REVERSE_OWNER_ESCAPE_PRIVATE']=='1' && phase=='owner_departed')
  end
  def self.rows(name,magic,limit=4096)
    path=File.join(IPC,name);return nil if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f|f.read(limit+1)}
    return nil unless raw && raw.bytesize<=limit && raw[-1,1]=="\n"
    lines=raw.split("\n");h=lines.shift.to_s.split("\t",-1)
    return nil unless h[0]==magic && h[1]=='online' && h[2]=='1'
    [h,lines]
  rescue IOError,SystemCallError;nil;end
  def self.number?(v,min=0,max=9007199254740991)
    v && v=~/\A[0-9]{1,16}\z/ && (min..max).include?(v.to_i)
  end
  def self.status
    r=rows('reverse-status.tsv','BS2REVERSE1',1024);return nil unless r && r[1].empty?
    h=r[0];return nil unless h.length==20 && PHASES.include?(h[4]) && h[6]=='2' && h[7]=='1'
    return nil unless [3,5,8,9,10,11,12,13,14,15,18].all?{|i|number?(h[i])} && ['0','1'].include?(h[16]) && ['0','1'].include?(h[17])
    {:lease=>h[3].to_i,:phase=>h[4],:offer=>h[5].to_i,:owner_actor=>h[8].to_i,:host_actor=>h[9].to_i,:origin=>[h[10].to_i,h[12].to_i,h[13].to_i],:event=>h[11].to_i,:troop=>h[14].to_i,:seq=>h[15].to_i,:bag_ready=>h[16]=='1',:paused=>h[17]=='1',:last_offer=>h[18].to_i,:outcome=>h[19]}
  end
  def self.same_status?(s)
    t=status
    t && [:lease,:offer,:phase,:seq,:owner_actor,:host_actor,:troop,:origin,:event].all?{|k|s[k]==t[k]}
  end
  def self.observation(s)
    r=rows('reverse-observation.tsv','BS2REVOBS1');return nil unless r
    h=r[0];return nil unless h.length==10 && [h[3],h[4],h[5]]==[s[:lease],s[:offer],s[:seq]].map{|v|v.to_s}
    return nil unless h[7]==s[:troop].to_s && h[6]=='active' && h[8]=='-1' && ['0','1'].include?(h[9])
    [['BS2OBS1',h[1],h[2],h[5],h[6],h[7],h[8],h[9]],r[1]]
  end
  def self.stats(s)
    r=rows('reverse-stats.tsv','BS2REVSTATS1');return nil unless r
    h=r[0];return nil unless h.length==6 && [h[3],h[4],h[5]]==[s[:lease],s[:offer],s[:seq]].map{|v|v.to_s}
    [['BS2STATS1',h[1],h[2],h[5]],r[1]]
  end
  def self.host_character(lease,offer)
    a=host_profile_state(lease,offer);a && a[:character]
  end
  def self.host_profile_state(lease,offer)
    r=rows('reverse-character-state.tsv','BS2REVCHAR1');return nil unless r
    h=r[0];return nil unless h.length==12 && h[3]==lease.to_s && h[4]==offer.to_s && h[5..11].all?{|v|number?(v)} && r[1].length<=20
    c={}
    [:template,:class_id,:level,:exp,:hp,:mp,:tp].each_with_index{|k,i|c[k]=h[5+i].to_i}
    return nil unless c[:template]>0 && c[:class_id]>0 && c[:level]>0 && c[:tp]<=100
    kinds={'N'=>:none,'W'=>:weapon,'A'=>:armor}
    equips=[];fidelity={}
    r[1].each do |line|
      a=line.split("\t");tag=a.shift
      if tag=='C'
        return nil unless a.length==3 && number?(a[0],equips.length,equips.length) && equips.length<16 && kinds.has_key?(a[1]) && number?(a[2],0,999999)
        kind=kinds[a[1]];id=a[2].to_i;return nil unless (kind==:none)==(id==0)
        equips<<[a[0].to_i,kind,id]
      elsif tag=='P'
        return nil if fidelity[:params] || a.length!=8 || !a.all?{|v|number?(v,0,999999999)}
        fidelity[:params]=a.map{|v|v.to_i}
      elsif ['S','L'].include?(tag)
        key=tag=='S' ? :skills : :learned
        return nil if fidelity[key] || a.length>128 || !a.all?{|v|number?(v,1,999999)}
        ids=a.map{|v|v.to_i};return nil unless ids==ids.sort.uniq
        fidelity[key]=ids
      elsif tag=='F'
        return nil if fidelity[:clean] || a.length!=3 || !number?(a[0],1,999999) || !number?(a[1],1,999999) || a[2]!='1'
        fidelity[:attack]=a[0].to_i;fidelity[:guard]=a[1].to_i;fidelity[:clean]=true
      else
        return nil
      end
    end
    return nil unless [:params,:skills,:learned,:attack,:guard,:clean].all?{|k|fidelity.has_key?(k)} && fidelity[:params][0]>0 && c[:hp]<=fidelity[:params][0] && c[:mp]<=fidelity[:params][1] && (fidelity[:learned]-fidelity[:skills]).empty?
    c[:equips]=equips;{:character=>c,:fidelity=>fidelity}
  end
  def self.input_state
    s=status;return nil unless s && input_phase?(s[:phase])
    r=rows('reverse-input.tsv','BS2REVINPUT1',16384);return nil unless r
    h=r[0];return nil unless h.length==10 && [h[3],h[4],h[5]]==[s[:lease],s[:offer],s[:seq]].map{|v|v.to_s}
    return nil unless number?(h[6],1) && number?(h[7],s[:host_actor],s[:host_actor]) && ['waiting','selected'].include?(h[8]) && ['0','1'].include?(h[9])
    choices=[];counts={}
    r[1].each do |line|
      f=line.split("\t");next if f[0]=='S'
      return nil unless [4,5].include?(f.length) && f[0]=='O' && ['skill','item','escape'].include?(f[1]) && number?(f[2],0,999999)
      if f.length==5
        return nil unless f[1]=='item' && number?(f[4],1,999999)
        counts[f[2].to_i]=f[4].to_i
      end
      targets=f[3].split(',');return nil unless !targets.empty? && targets.length<=8 && targets.all?{|v|v=~/\A-?[0-9]{1,2}\z/ && (-1..63).include?(v.to_i)}
      targets.each{|t|choices<<[f[1],f[2].to_i,t.to_i]}
    end
    return nil if choices.empty? || choices.length>512 || !same_status?(s)
    {:lease=>s[:lease],:offer=>s[:offer],:seq=>s[:seq],:id=>h[6].to_i,:actor=>h[7].to_i,:phase=>h[8],:paused=>s[:paused]||h[9]=='1',:choices=>choices,:item_counts=>counts}
  end
  def self.settlement(s)
    r=rows('reverse-settlement.tsv','BS2REVSET1',1024);return nil unless r && r[1].empty?
    h=r[0];return nil unless h.length==13 && [h[3],h[4]]==[s[:lease],s[:offer]].map{|v|v.to_s} && number?(h[5],1) && ['settlement_required','committed','retired','staging'].include?(h[6]) && h[7..10].all?{|v|['0','1'].include?(v)} && number?(h[11],1) && number?(h[12],1)
    {:lease=>h[3].to_i,:offer=>h[4].to_i,:seq=>h[5].to_i,:phase=>h[6],:host_staged=>h[7]=='1',:guest_staged=>h[8]=='1',:host_ack=>h[9]=='1',:guest_ack=>h[10]=='1',:bag_rev=>h[11].to_i,:char_rev=>h[12].to_i}
  end
  def self.result_settlement(s,participant,result=0)
    name=participant==1 ? 'reverse-result-host.tsv' : 'reverse-result-guest.tsv'
    r=rows(name,'BS2REVRESULT1',65536);return nil unless r
    h=r[0]
    return nil unless h.length==18 && [h[3],h[4],h[5]]==[s[:lease],s[:offer],s[:seq]].map{|v|v.to_s} && [0,1,2].include?(result) && h[6]==result.to_s && h[7]==participant.to_s && h[8]==s[:bag_rev].to_s && h[9]==s[:char_rev].to_s && h[10..17].all?{|v|number?(v)}
    decode_result(h,r[1],10)
  end
  def self.parity(s)
    r=rows('reverse-parity.tsv','BS2REVPAR1',1024);return nil unless r && r[1].empty?
    h=r[0];return nil unless h.length==19 && h[3]=='1' && [h[4],h[5]]==[s[:lease],s[:offer]].map{|v|v.to_s}
    return nil unless ['-1','0','2'].include?(h[6]) && h[7..18].all?{|v|number?(v)} && same_status?(s)
    attempt=h[8..10].map{|v|v.to_i};result=h[11..14].map{|v|v.to_i};last=h[15..18].map{|v|v.to_i}
    return nil unless [attempt,result,last].all?{|a|a.all?{|v|v==0} || a.all?{|v|v>0}}
    {:settlement_result=>h[6].to_i,:defeat_proof=>h[7].to_i,
     :attempt=>attempt[0]>0 ? attempt : nil,:escape_result=>result[0]>0 ? result : nil,:last_escape=>last[0]>0 ? last : nil}
  end
  def self.owner_status(s)
    r=rows('reverse-owner.tsv','BS2REVOWNER1',1024);return nil unless r && r[1].empty?
    h=r[0];return nil unless h.length==20 && h[3]=='1' && h[4..7]==[s[:lease],s[:offer],s[:seq],s[:phase]].map{|v|v.to_s}
    return nil unless [9,11,13,14,16].all?{|i|number?(h[i])} && [8,12,17,18,19].all?{|i|['0','1'].include?(h[i])} && same_status?(s)
    {:present=>h[8]=='1',:departure=>h[11].to_i,:proof=>h[16].to_i,:host_only=>h[17]=='1',:host_staged=>h[18]=='1',:guest_staged=>h[19]=='1'}
  end
  def self.owner_terminal(s)
    r=rows('reverse-owner-terminal.tsv','BS2REVTERM1',1024);return nil unless r && r[1].empty?
    h=r[0];return nil unless h.length==14 && h[3]=='1' && h[4..7]==[s[:lease],s[:offer],s[:seq],s[:phase]].map{|v|v.to_s}
    return nil unless ['-1','0','1','2'].include?(h[8]) && h[9..12].all?{|v|number?(v)} && ['-1','0','1'].include?(h[13]) && same_status?(s)
    {:result=>h[8].to_i,:pending_input=>h[9].to_i,:last_proof=>h[10].to_i,:last_input=>h[11].to_i,:last_departure=>h[12].to_i,:last_success=>h[13].to_i}
  end
  def self.item_status(s)
    r=rows('reverse-item-status.tsv','BS2REVITEM1',1024);return nil unless r && r[1].empty?
    h=r[0];return nil unless h.length==10 && h[3..5]==[s[:lease],s[:offer],s[:seq]].map{|v|v.to_s} && h[6..9].all?{|v|number?(v)} && same_status?(s)
    {:revision=>h[6].to_i,:pending=>h[7].to_i,:last_input=>h[8].to_i,:last_action=>h[9].to_i}
  end
  def self.current_bag(s)
    r=rows('reverse-current-bag.tsv','BS2REVCURRENT1',65536);return nil unless r
    h=r[0];return nil unless h.length==7 && h[3..4]==[s[:lease],s[:offer]].map{|v|v.to_s} && number?(h[5]) && number?(h[6],0,999999999)
    bag={:gold=>h[6].to_i,:item=>{},:weapon=>{},:armor=>{}}
    db={'I'=>[:item,$data_items],'W'=>[:weapon,$data_weapons],'A'=>[:armor,$data_armors]}
    return nil if r[1].length>2048
    r[1].each do |line|
      a=line.split("\t");return nil unless a.length==3 && db.has_key?(a[0]) && number?(a[1],1,999999) && number?(a[2],1,999999)
      kind,table=db[a[0]];id=a[1].to_i
      return nil unless table && table[id] && !bag[kind].has_key?(id)
      bag[kind][id]=a[2].to_i
    end
    return nil unless same_status?(s)
    {:revision=>h[5].to_i,:bag=>bag}
  end
  def self.partial(s)
    r=rows('reverse-partial.tsv','BS2REVPART1',1024);return nil unless r && r[1].empty?
    h=r[0];return nil unless h.length==16 && h[3]=='1' && [h[4],h[5],h[7]]==[s[:lease],s[:offer],s[:phase]].map{|v|v.to_s}
    return nil unless [6,8,9,10,14,15].all?{|i|number?(h[i])} && ['0','1','2'].include?(h[8]) && h[11..13].all?{|v|['0','1'].include?(v)} && same_status?(s)
    return nil if h[8]=='0'
    return nil unless h[6].to_i==s[:seq] && h[10].to_i>0 && h[10].to_i<h[6].to_i && h[9].to_i>0 && h[14].to_i>0 && h[15].to_i>0
    {:lease=>h[4].to_i,:offer=>h[5].to_i,:seq=>h[6].to_i,:phase=>h[7],:dead_slot=>h[8].to_i,:dead_actor=>h[9].to_i,
     :proof=>h[10].to_i,:host_reward=>h[11]=='1',:guest_reward=>h[12]=='1',:death_staged=>h[13]=='1',:bag_rev=>h[14].to_i,:char_rev=>h[15].to_i}
  end
  def self.partial_reward(meta)
    return nil unless meta && meta[:dead_slot]==1 && meta[:phase]=='settlement_required' && meta[:host_reward] && meta[:guest_reward]
    r=rows('reverse-partial-reward.tsv','BS2REVPREWARD1',65536);return nil unless r
    h=r[0];return nil unless h.length==18 && h[3..6]==[meta[:lease],meta[:offer],meta[:seq],meta[:proof]].map{|v|v.to_s} &&
      h[7]=='1' && h[8..9]==[meta[:bag_rev],meta[:char_rev]].map{|v|v.to_s} && h[10..17].all?{|v|number?(v)} && h[14]=='1'
    decode_result(h,r[1],10)
  end
  def self.escape_result(meta)
    r=rows('reverse-escape-result.tsv','BS2REVESC1',65536);return nil unless r && meta && meta.length==4
    h=r[0];return nil unless h.length==17 && h[3..6]==meta.map{|v|v.to_s} && h[7]=='1' && h[8]=='1' && h[9..16].all?{|v|number?(v)}
    decode_result(h,r[1],9)
  end
  def self.decode_result(h,payload,offset)
    char={};[:template,:class_id,:level,:exp,:hp,:mp,:tp].each_with_index{|k,i|char[k]=h[offset+i].to_i}
    return nil unless char[:template]>0 && char[:class_id]>0 && char[:level]>0 && char[:hp]>0 && char[:tp]<=100
    bag={:gold=>h[offset+7].to_i,:item=>{},:weapon=>{},:armor=>{}};return nil if bag[:gold]>999999999
    kinds={'N'=>:none,'W'=>:weapon,'A'=>:armor};bag_kinds={'I'=>:item,'W'=>:weapon,'A'=>:armor};equips=[];n=0
    payload.each do |line|
      a=line.split("\t");t=a.shift
      if t=='C'
        return nil unless a.length==3 && number?(a[0],equips.length,equips.length) && equips.length<16 && kinds.has_key?(a[1]) && number?(a[2],0,999999)
        k=kinds[a[1]];i=a[2].to_i;return nil unless (k==:none)==(i==0)
        equips<<[a[0].to_i,k,i]
      elsif t=='B'
        return nil unless a.length==3 && bag_kinds.has_key?(a[0]) && number?(a[1],1,999999) && number?(a[2],1,999999)
        k=bag_kinds[a[0]];i=a[1].to_i;n+=1
        return nil if n>2048 || bag[k].has_key?(i)
        bag[k][i]=a[2].to_i
      else
        return nil
      end
    end
    char[:equips]=equips
    return nil unless $data_actors[char[:template]] && $data_classes[char[:class_id]]
    db={:item=>$data_items,:weapon=>$data_weapons,:armor=>$data_armors}
    return nil unless equips.all?{|slot,kind,id| kind==:none || (db[kind] && db[kind][id])}
    return nil unless db.all?{|kind,table| bag[kind].keys.all?{|id|table && table[id]}}
    {:char=>char,:bag=>bag}
  end
  @pending=nil;@counter=0
  def self.pending?;!!@pending;end
  def self.receipt
    return nil unless @pending
    path=File.join(IPC,'reverse-receipt.tsv');raw=File.open(path,'rb'){|f|f.read(513)}
    return nil unless raw && raw.bytesize<=512 && raw[-1,1]=="\n"
    a=raw.strip.split("\t",3);return nil unless a[0]==@pending[:id]
    @last_receipt={:id=>a[0],:outcome=>a[1]};@pending=nil;a[1]
  rescue IOError,SystemCallError;nil;end
  def self.last_receipt;@last_receipt;end
  # Only an exact settlement ACK may be retried after a lost receipt. The
  # server treats that specific generation as idempotent.
  def self.reconcile_ack(key,already_acked,kind='reverse_settle_ack')
    receipt
    return unless @pending && @pending[:kind]==kind && ['reverse_settle_ack','reverse_escape_ack'].include?(kind) && @pending[:args]==key
    @pending=nil if already_acked || Time.now-@pending[:time]>3
  end
  def self.reconcile_death_stage(key,kind='reverse_settle_host')
    receipt
    return unless @pending && @pending[:kind]==kind && ['reverse_settle_host','reverse_host_only_finish'].include?(kind) && @pending[:args][0,key.length]==key
    @pending=nil
  end
  def self.reconcile_escape_choice(key)
    receipt
    return unless @pending && @pending[:kind]=='reverse_input_choose'
    a=@pending[:args]
    @pending=nil if a[0,2]==key[0,2] && a[3]==key[3] && a[4,3]==['escape',0,-1] && a[2]<key[2]
  end
  def self.reconcile_prepermit(p)
    receipt
    return unless @pending
    a=@pending[:args]
    if @pending[:kind]=='reverse_offer' && a[0]==p[:lease] && p[:stage]=='offer'
      @pending=nil
    elsif @pending[:kind]=='reverse_offer_bag' && a[0,2]==[p[:lease],p[:offer]] && p[:stage]=='bag'
      @pending=nil
    end
  end
  def self.retry_death_stage(key,kind='reverse_settle_host')
    receipt
    return true unless @pending
    return false unless @pending[:kind]==kind && ['reverse_settle_host','reverse_host_only_finish'].include?(kind) && @pending[:args][0,key.length]==key && Time.now-@pending[:time]>3
    @pending=nil
    true
  end
  def self.reconcile_ended_choice(lease,offer,proof)
    receipt
    return unless @pending && @pending[:kind]=='reverse_input_choose'
    a=@pending[:args]
    @pending=nil if a[0,2]==[lease,offer] && a[2]<proof
  end
  def self.reconcile_partial_stage(key,known_staged=false)
    receipt
    return true unless @pending
    return false unless @pending[:kind]=='reverse_partial_death_finish' && @pending[:args][0,7]==key
    return false unless known_staged || Time.now-@pending[:time]>3
    @pending=nil
    true
  end
  def self.reconcile_item_choice
    return unless ENV['BS2_REVERSE_ITEM1_PRIVATE']=='1'
    receipt
    return unless @pending && @pending[:kind]=='reverse_input_choose'
    a=@pending[:args];return unless a[4,2]==['item',1]
    s=status;return unless s
    r=rows('reverse-item-status.tsv','BS2REVITEM1',1024);return unless r && r[1].empty?
    h=r[0];return unless h.length==10 && h[3..5]==[s[:lease],s[:offer],s[:seq]].map{|v|v.to_s} && h[6..9].all?{|v|number?(v)} && same_status?(s)
    @pending=nil if a[0,2]==[s[:lease],s[:offer]] && h[6].to_i>0 && h[7]=='0' && h[8].to_i==a[3] && h[9].to_i>a[2]
  end
  def self.reconcile_waiting_choice(state)
    return false unless @pending && @pending[:kind]=='reverse_input_choose' && Time.now-@pending[:time]>3
    return false unless state[:phase]=='waiting' && !state[:paused]
    a=@pending[:args]
    return false unless a[0,4]==[state[:lease],state[:offer],state[:seq],state[:id]]
    # Never replay a choice automatically. A fresh exact waiting state
    # only allows the player to choose again.
    @pending=nil
    true
  end
  def self.send_command(kind,args,extra=[])
    receipt
    return false if @pending
    @counter+=1;req='RH'+Time.now.to_i.to_s+rand(1000000).to_s+@counter.to_s
    path=File.join(IPC,'reverse-command.tsv');tmp=path+'.host.tmp'
    File.open(tmp,'wb'){|f|f.puts(([req,kind]+args).join("\t"));extra.each{|row|f.puts(row.join("\t"))};f.flush}
    File.delete(path) if File.exist?(path)
    File.rename(tmp,path)
    @pending={:id=>req,:time=>Time.now,:kind=>kind,:args=>args.dup}
    req
  rescue IOError,SystemCallError;false
  ensure
    begin;File.delete(tmp) if tmp && File.exist?(tmp);rescue IOError,SystemCallError;end
  end
end
module BS2CoopReverseInput
  def self.read_state;BS2CoopReverseWire.input_state;end
  def self.receipt;BS2CoopReverseWire.receipt;end
  def self.send_choice(state,choice)
    current=read_state
    return false unless current && !current[:paused] && current[:phase]=='waiting'
    return false unless [:lease,:offer,:seq,:id,:actor].all?{|k|current[k]==state[k]} && current[:choices].include?(choice)
    return false unless BS2CoopReversePreview.host_input_alive?(current[:actor])
    BS2CoopReverseWire.send_command('reverse_input_choose',[current[:lease],current[:offer],current[:seq],current[:id],choice[0],choice[1],choice[2]])
  end
end
end
