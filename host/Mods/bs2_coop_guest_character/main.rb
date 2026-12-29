# encoding: UTF-8
# Guest's own equipment and progression; host combat clone remains authoritative.
module BS2CoopGuestCharacter
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  FIELDS=[:template,:class_id,:level,:exp,:hp,:mp,:tp]
  CODES={'W'=>:weapon,'A'=>:armor,'N'=>:none}
  @initial=nil;@role=nil;@pending=nil;@counter=0;@offered=false;@guest_revision=0;@template=nil
  def self.log(*v)
    File.open(File.join(ROOT,'character.log'),'ab'){|f|f.puts(v.join(' '))}
  rescue StandardError
    nil
  end
  def self.read_state
    p=File.join(IPC,'guest-character-state.tsv')
    return nil if Time.now-File.mtime(p)>2
    raw=File.open(p,'rb'){|f|f.read(2049)}
    return nil unless raw && raw.bytesize<=2048 && raw[-1,1]=="\n"
    rows=raw.split("\n");h=rows.shift.to_s.split("\t")
    return nil unless h.length>=4 && h[0]=='BS2CHAR1' && h[1]=='online' &&
      ['1','2'].include?(h[2]) && h[3]=~/\A[0-9]{1,16}\z/
    rev=h[3].to_i
    result={:role=>h[2].to_i,:revision=>rev,:character=>nil}
    return result if rev==0
    return nil unless h.length==11 && h[4..-1].all?{|v|v=~/\A[0-9]{1,16}\z/}
    value={}
    FIELDS.each_with_index{|k,i|value[k]=h[i+4].to_i}
    value[:equips]=[]
    rows.each do |line|
      a=line.split("\t")
      if a[0]=='P' && a.length==5 && a[1]=~/\A[0-9]{1,16}\z/ && a[2]=~/\A[0-9]{1,2}\z/ && CODES.has_key?(a[3]) && a[4]=~/\A[0-9]{1,6}\z/
        result[:equip_request]=[a[1].to_i,a[2].to_i,CODES[a[3]],a[4].to_i]
      elsif a[0]=='R' && a.length==3 && a[1]=~/\A[0-9]{1,16}\z/ && ['0','1'].include?(a[2])
        result[:equip_result]=[a[1].to_i,a[2]=='1']
      else
        return nil unless a.length==3 && a[0]=~/\A[0-9]{1,2}\z/ && a[0].to_i==value[:equips].length &&
          CODES.has_key?(a[1]) && a[2]=~/\A[0-9]{1,6}\z/
        value[:equips]<<[a[0].to_i,CODES[a[1]],a[2].to_i]
      end
    end
    return nil if value[:equips].length>16
    result[:character]=value
    result
  rescue IOError,SystemCallError
    nil
  end
  def self.capture(actor,template)
    equips=actor.equips.each_with_index.map do |item,i|
      if item.is_a?(RPG::Weapon)
        [i,:weapon,item.id]
      elsif item.is_a?(RPG::Armor)
        [i,:armor,item.id]
      else
        [i,:none,0]
      end
    end
    {:template=>template,:class_id=>actor.class_id,:level=>actor.level,:exp=>actor.exp.to_i,
      :hp=>actor.hp.to_i,:mp=>actor.mp.to_i,:tp=>actor.tp.to_i,:equips=>equips}
  end
  def self.export
    return nil unless defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id && @template && $game_actors
    actor=$game_actors[BS2CoopGuestSlot.guest_id]
    actor ? capture(actor,@template) : nil
  end
  # Some original actor IDs use alternate equipment layouts. Keep that
  # layout on the disposable guest clone rather than falling back to five slots.
  def self.bind_template_slots(actor,template)
    return false unless actor && $data_actors[template]
    actor.instance_variable_set(:@bs2_template_actor_id,template)
    slots=actor.equip_slots
    items=actor.instance_variable_get(:@equips)
    return false unless items.is_a?(Array) && slots.length<=16 && items.length<=slots.length
    items << Game_BaseItem.new while items.length<slots.length
    true
  end
  def self.import_checkpoint(value)
    return false unless value.is_a?(Hash) && value[:template].is_a?(Integer) && value[:template]>0
    @template=value[:template]
    if defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id && $game_actors
      return false unless bind_template_slots($game_actors[BS2CoopGuestSlot.guest_id],@template)
    end
    true
  end
  def self.initial_state
    s=read_state
    s && s[:role]==1 ? s[:character] : nil
  end
  def self.item_for(kind,id)
    return nil if kind==:none
    kind==:weapon ? $data_weapons[id] : $data_armors[id]
  end
  def self.apply(actor,value,initial=false)
    return false unless actor && value && actor.class_id==value[:class_id]
    if actor.exp.to_i!=value[:exp]
      actor.change_exp(value[:exp],false)
    end
    actor.change_level(value[:level],false) if actor.level!=value[:level]
    value[:equips].each do |slot,kind,id|
      next unless slot<actor.equip_slots.length
      item=item_for(kind,id)
      next if kind!=:none && (!item || item.etype_id!=actor.equip_slots[slot] || !actor.equippable?(item))
      next if actor.equips[slot].equal?(item)
      actor.force_change_equip(slot,item)
    end
    actor.hp=[[value[:hp],0].max,actor.mhp].min
    actor.mp=[[value[:mp],0].max,actor.mmp].min
    actor.tp=[[value[:tp],0].max,100].min
    true
  rescue StandardError=>e
    log('CHARACTER_APPLY_ERROR',e.class,e.message)
    false
  end
  def self.apply_initial(actor,profile)
    state=initial_state
    return false unless state && profile && state[:template]==profile[:actor] && state[:class_id]==profile[:class_id]
    @template=state[:template]
    return false unless bind_template_slots(actor,@template)
    ok=if defined?(BS2CoopGuestInventory)
      BS2CoopGuestInventory.with_bag{apply(actor,state,true)}
    else
      apply(actor,state,true)
    end
    log('INITIAL_CHARACTER_APPLIED',@template,actor.id,ok)
    ok
  end
  def self.submit(value,revision=nil)
    @counter+=1
    req='C'+Time.now.to_i.to_s+rand(1000000).to_s+@counter.to_s
    file=File.join(IPC,revision ? 'guest-character-update.tsv' : 'guest-character-offer.tsv')
    header=[req];header<<revision if revision
    header+=FIELDS.map{|k|value[k]}
    File.open(file,'wb') do |f|
      f.puts(header.join("\t"))
      value[:equips].each do |slot,kind,id|
        code=CODES.keys.find{|k|CODES[k]==kind}
        f.puts([slot,code,id].join("\t"))
      end
    end
    @pending=[req,Time.now]
    log('CHARACTER_SENT',revision || 'offer',value[:level])
    true
  rescue IOError,SystemCallError
    false
  end
  def self.receipt
    return unless @pending
    req,t=@pending
    begin
      p=File.join(IPC,'guest-character-receipt.tsv')
      raw=File.open(p,'rb'){|f|f.read(513)}
      a=raw.to_s.split("\t")
      if a[0]==req && raw[-1,1]=="\n"
        @pending=nil
        log('CHARACTER_RECEIPT',a[1])
        return
      end
    rescue IOError,SystemCallError
    end
    @pending=nil if Time.now-t>5
  end
  def self.equip_send(kind,args)
    @counter+=1
    req='Q'+Time.now.to_i.to_s+rand(1000000).to_s+@counter.to_s
    File.open(File.join(IPC,'guest-equip-command.tsv'),'wb'){|f|f.puts(([req,kind]+args).join("\t"))}
    req
  rescue IOError,SystemCallError
    false
  end
  def self.host_equip(state,actor)
    p=state[:equip_request]
    if p && @last_equip_id!=p[0] && !@equip_wait && !$game_party.in_battle
      rid,slot,kind,id=p
      @last_equip_id=rid
      item=item_for(kind,id)
      accepted=false
      if slot>=0 && slot<actor.equip_slots.length && (kind==:none || (item && item.etype_id==actor.equip_slots[slot] && actor.equippable?(item)))
        old=actor.equips[slot]
        bag=defined?(BS2CoopGuestInventory) ? BS2CoopGuestInventory.export : nil
        owned=kind==:none || old.equal?(item) || (bag && (bag[kind][id]||0)>0)
        if owned && bag
          BS2CoopGuestInventory.with_bag{actor.change_equip(slot,item)}
          accepted=actor.equips[slot].equal?(item)
        end
      end
      @equip_wait=[rid,accepted,slot,kind,id]
      log('HOST_EQUIP_ACTUAL',rid,slot,kind,id,accepted)
    end
    if @equip_wait
      rid,accepted,slot,kind,id=@equip_wait
      if !accepted || state[:character][:equips][slot]==[slot,kind,id]
        @equip_wait=nil if equip_send('resolve',[rid,accepted ? 1 : 0])
      end
    end
  end
  def self.guest_local_actor?(actor)
    @role==2 && !@applying && defined?(BS2Progress) && BS2Progress.saving_blocked? &&
      $game_party && $game_party.leader.equal?(actor) &&
      !(defined?(BS2CoopNativePreview) && BS2CoopNativePreview.active?)
  end
  def self.request_equip(slot,item)
    state=read_state
    return false unless state && state[:role]==2 && state[:character] && !state[:equip_request] && !@guest_equip_pending
    return false unless slot>=0 && slot<state[:character][:equips].length
    kind=item.nil? ? :none : (item.is_a?(RPG::Weapon) ? :weapon : :armor)
    id=item ? item.id : 0
    code=CODES.keys.find{|k|CODES[k]==kind}
    revision=state[:revision]
    req=equip_send('request',[revision,slot,code,id])
    return false unless req
    @guest_equip_pending={:req=>req,:rev=>revision,:slot=>slot,:code=>code,:id=>id,
      :base=>state[:character][:equips][slot],:template=>state[:character][:template],
      :class_id=>state[:character][:class_id],:last_result=>(state[:equip_result] || [0])[0],:time=>Time.now,:retry=>false}
    log('GUEST_EQUIP_SENT',slot,code,id,revision)
    true
  end
  def self.guest_equip_tick(state)
    p=@guest_equip_pending
    return unless p
    if Time.now-p[:time]>25
      @guest_equip_pending=nil;log('GUEST_EQUIP_TIMEOUT');return
    end
    raw=File.open(File.join(IPC,'guest-equip-receipt.tsv'),'rb'){|f|f.read(513)}
    a=raw.to_s.strip.split("\t",3)
    return unless a[0]==p[:req] && raw[-1,1]=="\n"
    if a[1]=='rejected'
      if a[2]=='stale character revision' && !p[:retry]
        return unless state[:revision]>p[:rev]
        value=state[:character]
        if !state[:equip_request] && value[:template]==p[:template] && value[:class_id]==p[:class_id] && value[:equips][p[:slot]]==p[:base]
          req=equip_send('request',[state[:revision],p[:slot],p[:code],p[:id]])
          if req
            p[:req]=req;p[:rev]=state[:revision];p[:retry]=true
            log('GUEST_EQUIP_RETRIED',p[:slot],p[:rev]);return
          end
        end
      end
      @guest_equip_pending=nil;log('GUEST_EQUIP_REJECTED',a[2]);return
    end
    result=state[:equip_result]
    if result && result[0]>p[:last_result] && !state[:equip_request]
      @guest_equip_pending=nil;log('GUEST_EQUIP_RESULT',result[0],result[1])
    end
  rescue IOError,SystemCallError
    nil
  end
  def self.host_tick
    return if (defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?) || (defined?(BS2CoopReverseHostJoin) && BS2CoopReverseHostJoin.busy?)
    return if defined?(BS2CoopHostDeath) && BS2CoopHostDeath.running?
    return if defined?(BS2CoopSolo) && BS2CoopSolo.host_combat_locked?
    state=read_state
    return unless state && state[:role]==1
    @role=1;receipt
    return unless state[:character] && defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id && $game_actors
    actor=$game_actors[BS2CoopGuestSlot.guest_id]
    return unless actor
    @template||=state[:character][:template]
    host_equip(state,actor)
    value=capture(actor,@template)
    submit(value,state[:revision]) if !@pending && value!=state[:character]
  rescue StandardError=>e
    log('HOST_CHARACTER_ERROR',e.class,e.message)
  end
  def self.guest_tick
    return if defined?(BS2CoopSolo) && BS2CoopSolo.guest_busy?
    state=read_state
    return unless state && state[:role]==2 && defined?(BS2Progress) && BS2Progress.saving_blocked? && $game_party
    return if defined?(BS2CoopNativePreview) && BS2CoopNativePreview.active?
    actor=$game_party.leader
    return unless actor
    @role=2;receipt
    if state[:character]
      value=state[:character]
      if actor.id!=value[:template] || actor.class_id!=value[:class_id]
        log('GUEST_CHARACTER_MISMATCH',actor.id,actor.class_id,value[:template],value[:class_id]) if @guest_revision!=state[:revision]
        @guest_revision=state[:revision]
        return
      end
      if @guest_revision!=state[:revision]
        @applying=true
        begin
          apply(actor,value)
        ensure
          @applying=false
        end
        BS2CoopGuestInventory.map_tick if defined?(BS2CoopGuestInventory)
        if defined?(Scene_Equip) && SceneManager.scene.is_a?(Scene_Equip)
          [:@slot_window,:@item_window,:@status_window].each do |ivar|
            w=SceneManager.scene.instance_variable_get(ivar)
            w.refresh if w && w.respond_to?(:refresh)
          end
        end
        @guest_revision=state[:revision]
        log('GUEST_CHARACTER_APPLIED',@guest_revision,actor.level,actor.hp)
      end
      guest_equip_tick(state)
    elsif !@offered && !@pending
      @offered=submit(capture(actor,actor.id))
    end
  rescue StandardError=>e
    log('GUEST_CHARACTER_ERROR',e.class,e.message)
  end
end
if defined?(Scene_Base) && Scene_Base.method_defined?(:update_basic)
  class Scene_Base
    alias_method :bs2_character_orig_basic,:update_basic
    def update_basic(*args,&block)
      result=bs2_character_orig_basic(*args,&block)
      t=(@bs2_character_ticks||0)+1;@bs2_character_ticks=t
      if t%12==1
        BS2CoopGuestCharacter.host_tick
        BS2CoopGuestCharacter.guest_tick
      end
      result
    end
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update)
  class Scene_Map
    alias_method :bs2_character_orig_map,:update
    def update(*args,&block)
      result=bs2_character_orig_map(*args,&block)
      t=(@bs2_character_map_ticks||0)+1;@bs2_character_map_ticks=t
      BS2CoopGuestCharacter.guest_tick if t%12==1
      result
    end
  end
end
BS2CoopGuestCharacter.log('HOOK installed')

if defined?(Game_Actor) && Game_Actor.method_defined?(:change_equip)
  class Game_Actor
    alias_method :bs2_character_orig_change_equip,:change_equip
    def change_equip(slot,item)
      if BS2CoopGuestCharacter.guest_local_actor?(self)
        BS2CoopGuestCharacter.request_equip(slot,item)
        return
      end
      bs2_character_orig_change_equip(slot,item)
    end
  end
end

if defined?(Game_Actor) && Game_Actor.method_defined?(:equip_slots)
  class Game_Actor
    alias_method :bs2_template_slots_original,:equip_slots
    def equip_slots(*args,&block)
      return bs2_template_slots_original(*args,&block) unless @bs2_template_actor_id
      original_id=@actor_id
      begin
        @actor_id=@bs2_template_actor_id
        bs2_template_slots_original(*args,&block)
      ensure
        @actor_id=original_id
      end
    end
  end
end
