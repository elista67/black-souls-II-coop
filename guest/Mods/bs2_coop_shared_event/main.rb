# encoding: UTF-8
# Candidate shared-progress adapter. Only explicitly verified self-switches.
# This replaces the original one-switch adapter in a later tested deployment.
module BS2Progress
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  # These two adjacent gate keys are first so a bounded patch never splits them.
  RULES={'ss.37.18.A'=>[37,18,'A'],'s.141'=>[:switch,141],'ss.53.13.A'=>[53,13,'A'],'s.129'=>[:switch,129],'ss.29.15.A'=>[29,15,'A'],'ss.51.95.A'=>[51,95,'A'],'ss.101.16.A'=>[101,16,'A'],'ss.101.16.B'=>[101,16,'B'],'ss.101.16.C'=>[101,16,'C'],'ss.101.16.D'=>[101,16,'D'],'s.506'=>[:switch,506],'s.501'=>[:switch,501],'s.502'=>[:switch,502],'s.107'=>[:switch,107],'ss.29.24.D'=>[29,24,'D'],'ss.37.8.D'=>[37,8,'D'],'ss.37.31.D'=>[37,31,'D'],'ss.37.32.D'=>[37,32,'D'],'ss.37.33.D'=>[37,33,'D'],'ss.37.34.D'=>[37,34,'D'],'ss.37.35.D'=>[37,35,'D'],'ss.37.36.D'=>[37,36,'D'],'ss.37.38.D'=>[37,38,'D'],'ss.37.39.D'=>[37,39,'D'],'ss.37.40.D'=>[37,40,'D'],'ss.37.42.D'=>[37,42,'D'],'ss.37.43.D'=>[37,43,'D'],'ss.37.44.D'=>[37,44,'D'],'ss.37.45.D'=>[37,45,'D'],'ss.37.46.D'=>[37,46,'D'],'ss.37.48.D'=>[37,48,'D'],'ss.37.49.D'=>[37,49,'D'],'ss.37.50.D'=>[37,50,'D'],'ss.37.51.D'=>[37,51,'D'],'ss.37.52.D'=>[37,52,'D'],'ss.47.7.D'=>[47,7,'D'],'ss.51.13.D'=>[51,13,'D'],'ss.51.14.D'=>[51,14,'D'],'ss.51.15.D'=>[51,15,'D'],'ss.51.16.D'=>[51,16,'D'],'ss.53.15.D'=>[53,15,'D'],'ss.53.16.D'=>[53,16,'D'],'ss.53.17.D'=>[53,17,'D'],'ss.53.19.D'=>[53,19,'D'],'ss.53.20.D'=>[53,20,'D'],'ss.53.21.D'=>[53,21,'D'],'ss.29.19.A'=>[29,19,'A'],'ss.37.55.A'=>[37,55,'A'],'ss.37.56.A'=>[37,56,'A'],'ss.37.58.A'=>[37,58,'A'],'ss.37.59.A'=>[37,59,'A'],'ss.37.60.A'=>[37,60,'A'],'ss.37.61.A'=>[37,61,'A'],'ss.37.62.A'=>[37,62,'A'],'ss.37.63.A'=>[37,63,'A'],'ss.37.64.A'=>[37,64,'A'],'ss.37.65.A'=>[37,65,'A'],'ss.37.66.A'=>[37,66,'A'],'ss.37.67.A'=>[37,67,'A'],'ss.37.69.A'=>[37,69,'A'],'ss.37.70.A'=>[37,70,'A'],'ss.37.72.A'=>[37,72,'A'],'ss.37.73.A'=>[37,73,'A'],'ss.37.74.A'=>[37,74,'A'],'ss.47.12.A'=>[47,12,'A'],'ss.47.13.A'=>[47,13,'A'],'ss.47.14.A'=>[47,14,'A'],'ss.47.15.A'=>[47,15,'A'],'ss.47.16.A'=>[47,16,'A'],'ss.51.61.A'=>[51,61,'A'],'ss.51.62.A'=>[51,62,'A'],'ss.51.63.A'=>[51,63,'A'],'ss.51.64.A'=>[51,64,'A'],'ss.51.65.A'=>[51,65,'A'],'ss.52.27.A'=>[52,27,'A'],'ss.53.22.A'=>[53,22,'A'],'ss.53.23.A'=>[53,23,'A'],'ss.53.24.A'=>[53,24,'A'],'ss.53.25.A'=>[53,25,'A'],'ss.53.26.A'=>[53,26,'A'],'ss.53.27.A'=>[53,27,'A'],'ss.53.28.A'=>[53,28,'A'],'ss.53.29.A'=>[53,29,'A'],'ss.53.57.A'=>[53,57,'A'],'ss.53.59.A'=>[53,59,'A'],'ss.53.60.A'=>[53,60,'A'],'s.27'=>[:switch,27],'s.51'=>[:switch,51],'s.174'=>[:switch,174],'ss.1.6.A'=>[1,6,'A'],'ss.1.6.B'=>[1,6,'B'],'ss.101.9.A'=>[101,9,'A'],'v.11'=>[:variable,11],'s.108'=>[:switch,108],'s.109'=>[:switch,109]}
  if BS2BuildProfile.full?
    RULES.delete('ss.37.8.D')
    RULES['ss.37.37.D']=[37,37,'D']
  end
  STAGED_QUEST_KEYS=['s.108','s.109']
  MAP101_QUEST_KEYS=['s.501','s.502']
  STAGED_REWARD_KEYS=['ss.101.16.A','ss.101.16.B','ss.101.16.C','ss.101.16.D','s.506']
  CHOICE_REWARD_KEYS=['ss.51.95.A']
  BONFIRE_KEYS=['ss.29.15.A']
  BONFIRE37_KEYS=['ss.37.18.A','s.141']
  BONFIRE53_KEYS=['ss.53.13.A','s.129']
  QUEST_KEYS=['s.27','s.51','s.174','ss.1.6.A','ss.1.6.B','ss.101.9.A','v.11']+STAGED_QUEST_KEYS+MAP101_QUEST_KEYS+STAGED_REWARD_KEYS+CHOICE_REWARD_KEYS+BONFIRE_KEYS+BONFIRE37_KEYS+BONFIRE53_KEYS
  @enabled=false
  @pending=nil
  @disabled=false
  @seq=0
  def self.log(*v)
    File.open(File.join(ROOT,'progress.log'),'ab'){|f|f.puts(v.join(' '))}
  rescue StandardError
    nil
  end
  def self.read_state
    p=File.join(IPC,'progress.tsv')
    return nil if Time.now-File.mtime(p)>2
    raw=File.open(p,'rb'){|f|f.read(262145)}
    return nil unless raw && raw.bytesize<=262144 && raw[-1,1]=="\n"
    rows=raw.split("\n")
    h=rows.shift.to_s.split("\t")
    return nil unless h.length==4 && h[0]=='BS2PROGRESS1' && h[1]=='online' &&
      ['1','2'].include?(h[2]) && h[3]=~/\A[0-9]{1,16}\z/
    values={}
    rows.each do |line|
      a=line.split("\t")
      next unless a.length==3 && RULES.has_key?(a[1])
      return nil if values.has_key?(a[1])
      if RULES[a[1]][0]==:variable
        return nil unless a[0]=='V' && a[2]=~/\A-?[0-9]{1,10}\z/ && valid_value?(RULES[a[1]],a[2].to_i)
        values[a[1]]=a[2].to_i
      else
        return nil unless a[0]=='F' && ['0','1'].include?(a[2])
        values[a[1]]=(a[2]=='1')
      end
    end
    {:role=>h[2].to_i,:revision=>h[3].to_i,:values=>values}
  rescue IOError,SystemCallError
    nil
  end
  def self.safe_map?
    $game_map && $game_player && $game_message && $game_self_switches && $game_switches && $game_variables &&
      !$game_map.interpreter.running? && !$game_message.busy? && !$game_player.transfer?
  end
  # Exact original opening route: Map185 -> Map7 class -> Map110 ->
  # Map97/98 player-controlled region events -> Map99 -> Map1. Map99's
  # original event continues executing after transfer to Map1, so wait
  # for the first genuinely safe native map frame before opening co-op.
  INTRO_MAPS=[185,7,110,97,98,99].freeze
  def self.class_ready?
    return false unless $game_map && $game_party && $game_switches && $game_variables && $game_self_switches
    selection=$game_variables[6];actor=$game_party.leader
    if INTRO_MAPS.include?($game_map.map_id) || !$game_switches[102] ||
      !selection.is_a?(Integer) || !(1..9).include?(selection) || !actor || actor.id!=selection+1
      @intro_ready_party=nil;@intro_ready_selection=nil
      return false
    end
    # Runtime-only latch tied to the actual new/loaded native party. It
    # cannot survive a different loaded party or a return to the intro.
    return true if @intro_ready_party.equal?($game_party) && @intro_ready_selection==selection
    return false unless safe_map?
    @intro_ready_party=$game_party;@intro_ready_selection=selection
    true
  rescue StandardError
    false
  end
  # Original intro remains private on both peers, even on a revisit.
  def self.personal_intro_map?
    !$game_map || INTRO_MAPS.include?($game_map.map_id) || !class_ready?
  end
  def self.rule_applies?(parts)
    parts[0]==:switch || parts[0]==:variable || parts[0]==$game_map.map_id || parts[0,2]==[101,16] || parts[0,2]==[51,95] || parts[0,2]==[29,15] || parts[0,2]==[37,18] || parts[0,2]==[53,13] ||
      (parts[2]=='A' && defined?(BS2CoopEventInteraction) && BS2CoopEventInteraction::PICKUPS.has_key?(parts[0,2]))
  end
  def self.valid_value?(parts,value)
    parts[0]==:variable ? (value.is_a?(Integer) && (-1000000000..1000000000).include?(value)) : (value==true || value==false)
  end
  # Never read or mutate the migrated D flag against a mismatched native event.
  def self.require_profile_rule!(parts)
    return true unless BS2BuildProfile.full? && parts==[37,37,'D']
    return true if @full_tier_source_reviewed
    source=load_data('Data/Map037.rvdata2').events[37]
    raise 'full profile route identity mismatch' unless defined?(BS2CoopSolo) && BS2CoopSolo.reviewed_full_origin?(source,37)
    @full_tier_source_reviewed=true
  rescue StandardError
    @disabled=true
    raise
  end
  def self.local_value(parts)
    require_profile_rule!(parts)
    return $game_variables[parts[1]] if parts[0]==:variable
    parts[0]==:switch ? !!$game_switches[parts[1]] : !!$game_self_switches[parts]
  end
  def self.set_local(parts,value)
    require_profile_rule!(parts)
    return unless valid_value?(parts,value)
    if parts[0]==:switch
      $game_switches[parts[1]]=value
    elsif parts[0]==:variable
      $game_variables[parts[1]]=value
    else
      $game_self_switches[parts]=value
    end
    $game_map.need_refresh=true
  end
  def self.saving_blocked?; @enabled; end
  def self.enable
    return unless safe_map? && class_ready?
    data=read_state
    if data && data[:role]==2 && !@enabled
      return unless defined?(BS2CoopGuestCharacter) && BS2CoopGuestCharacter.native_identity_ready?
      @enabled=true
      log('GUEST_PROGRESS_ENABLED')
    end
  end
  # First choose a character and finish the initial map. Never force travel.
  def self.auto_enable
    return if @enabled || ENV['BS2_COOP_AUTO_JOIN']!='1'
    return unless safe_map? && $game_map.map_id!=1 && class_ready?
    data=read_state
    return unless data && data[:role]==2
    enable
    log('GUEST_PROGRESS_AUTO_ENABLED',$game_map.map_id) if @enabled
  end
  def self.check_receipt
    return true unless @pending
    req,t0=@pending
    begin
      p=File.join(IPC,'progress-receipt.tsv')
      a=File.open(p,'rb'){|f|f.read(1024)}.split("\t")
      if a[0]==req
        log('PATCH_RECEIPT',a[1])
        @pending=nil
        return false
      end
    rescue IOError,SystemCallError
      nil
    end
    if Time.now-t0>5
      @disabled=true
      log('DISABLED receipt timeout')
    end
    false
  end
  def self.publish(revision,rows)
    return if rows.empty?
    @seq+=1
    req='w'+Time.now.to_i.to_s+@seq.to_s
    p=File.join(IPC,'progress-patch.tsv')
    tmp=p+'.tmp'
    File.open(tmp,'wb') do |f|
      f.puts([req,revision].join("\t"))
      rows.first(16).each{|k,v|f.puts([k,v.is_a?(Integer) ? v : (v ? 1 : 0)].join("\t"))}
    end
    # Destination is this adapter's own transient command file only.
    File.delete(p) if File.exist?(p)
    File.rename(tmp,p)
    @pending=[req,Time.now]
    log('PATCH_SENT',req,revision,rows.length)
  end
  def self.update
    return if @disabled || !safe_map? || !class_ready?
    data=read_state
    return unless data
    return if data[:role]==2 && defined?(BS2CoopSolo) && BS2CoopSolo.guest_busy?
    values=data[:values]
    if data[:role]==1
      return unless check_receipt
      rows=[]
      RULES.each do |key,parts|
        next if defined?(BS2CoopSolo) && BS2CoopSolo.owns_flag?(parts)
        next unless rule_applies?(parts)
        val=local_value(parts)
        next unless valid_value?(parts,val)
        rows << [key,val] if values[key]!=val
      end
      publish(data[:revision],rows)
    elsif @enabled
      return unless defined?(BS2CoopGuestCharacter) && BS2CoopGuestCharacter.native_identity_ready?(true)
      RULES.each do |key,parts|
        next if defined?(BS2CoopSolo) && BS2CoopSolo.owns_flag?(parts)
        next unless values.has_key?(key) && rule_applies?(parts)
        val=values[key]
        next if local_value(parts)==val
        set_local(parts,val)
        log('GUEST_APPLIED',key,val,data[:revision])
      end
    end
  rescue StandardError=>e
    @disabled=true
    log('DISABLED',e.class,e.message)
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update)
  class Scene_Map
    alias_method :bs2_progress_orig_update,:update
    def update(*args,&block)
      result=bs2_progress_orig_update(*args,&block)
      t=(@bs2_progress_ticks||0)+1
      @bs2_progress_ticks=t
      BS2Progress.enable if Input.trigger?(:F9)
      if t%6==1
        BS2Progress.auto_enable
        BS2Progress.update
      end
      result
    end
  end
end
if defined?(DataManager)
  singleton=class << DataManager;self;end
  [:save_game,:save_game_without_rescue].each do |method|
    original=('bs2_progress_orig_'+method.to_s).to_sym
    if DataManager.respond_to?(method)
      singleton.class_eval do
        alias_method original,method
        define_method(method) do |*args,&block|
          if BS2Progress.saving_blocked?
            BS2Progress.log('SAVE_BLOCKED progress test')
            false
          else
            send(original,*args,&block)
          end
        end
      end
    end
  end
end
BS2Progress.log('HOOK installed')
