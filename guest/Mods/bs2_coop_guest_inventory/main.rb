# encoding: UTF-8
# Separate guest backpack. During a guest action, use the original engine
# with the guest's inventory context, then restore the host's own bag.
module BS2CoopGuestInventory
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  FIELDS={:item=>:@items,:weapon=>:@weapons,:armor=>:@armors,:gold=>:@gold}
  CODES={'I'=>:item,'W'=>:weapon,'A'=>:armor}
  @bag=nil;@role=nil;@pending=nil;@counter=0;@offered=false;@guest_revision=0;@depth=0
  def self.log(*v)
    File.open(File.join(ROOT,'guest-inventory.log'),'ab'){|f|f.puts(v.join(' '))}
  rescue StandardError
    nil
  end
  def self.empty
    {:item=>{},:weapon=>{},:armor=>{},:gold=>0}
  end
  def self.party_bag
    return empty unless $game_party
    FIELDS.inject({}) do |h,(kind,ivar)|
      v=$game_party.instance_variable_get(ivar)
      h[kind]=kind==:gold ? v.to_i : (v.is_a?(Hash) ? v.dup : {})
      h
    end
  end
  def self.apply_party(bag)
    FIELDS.each{|kind,ivar|$game_party.instance_variable_set(ivar,kind==:gold ? bag[kind].to_i : bag[kind].dup)}
  end
  def self.copy_bag(bag)
    {:item=>bag[:item].dup,:weapon=>bag[:weapon].dup,:armor=>bag[:armor].dup,:gold=>bag[:gold].to_i}
  end
  def self.export
    @bag ? copy_bag(@bag) : nil
  end
  def self.import_checkpoint(bag)
    return false unless valid?(bag)
    @bag=copy_bag(bag)
    log('BAG_CHECKPOINT_RESTORED')
    true
  end
  def self.valid?(bag)
    return false unless bag.is_a?(Hash) && bag.keys.sort==FIELDS.keys.sort && bag[:gold].is_a?(Integer) && (0..999999999).include?(bag[:gold])
    n=0
    [:item,:weapon,:armor].each do |kind|
      rows=bag[kind]
      return false unless rows.is_a?(Hash)
      rows.each do |id,count|
        return false unless id.is_a?(Integer) && (1..999999).include?(id) && count.is_a?(Integer) && (0..999999).include?(count)
        n+=1 if count>0
      end
    end
    n<=2048
  end
  def self.canonical(bag)
    result=copy_bag(bag)
    [:item,:weapon,:armor].each{|k|result[k].delete_if{|id,n|n<=0}}
    result
  end
  def self.read_state
    p=File.join(IPC,'guest-bag-state.tsv')
    return nil if Time.now-File.mtime(p)>2
    raw=File.open(p,'rb'){|f|f.read(65537)}
    return nil unless raw && raw.bytesize<=65536 && raw[-1,1]=="\n"
    rows=raw.split("\n");h=rows.shift.to_s.split("\t")
    return nil unless h.length==5 && h[0]=='BS2BAG1' && h[1]=='online' &&
      ['1','2'].include?(h[2]) && h[3]=~/\A[0-9]{1,16}\z/ && h[4]=~/\A[0-9]{1,9}\z/
    rev=h[3].to_i
    bag=empty;bag[:gold]=h[4].to_i
    rows.each do |line|
      a=line.split("\t")
      return nil unless a.length==3 && CODES.has_key?(a[0]) && a[1]=~/\A[0-9]{1,6}\z/ && a[2]=~/\A[0-9]{1,6}\z/
      k=CODES[a[0]];id=a[1].to_i;count=a[2].to_i
      return nil if bag[k].has_key?(id) || count<=0
      bag[k][id]=count
    end
    return nil unless valid?(bag)
    {:role=>h[2].to_i,:revision=>rev,:bag=>rev>0 ? bag : nil}
  rescue IOError,SystemCallError
    nil
  end
  def self.ready?; !!@bag; end
  def self.items
    return [] unless @bag
    @bag[:item].keys.sort.map{|id|$data_items[id]}.compact
  end
  def self.item_number(item)
    return 0 unless @bag && item && item.is_a?(RPG::Item)
    (@bag[:item][item.id]||0).to_i
  end
  def self.guest_actor?(actor)
    @role==1 && defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id && actor.id==BS2CoopGuestSlot.guest_id
  end
  def self.with_bag
    return yield if @depth>0
    old=FIELDS.inject({}){|h,(kind,ivar)|h[kind]=$game_party.instance_variable_get(ivar);h}
    target=@bag || empty
    @depth+=1
    begin
      apply_party(target)
      yield
    ensure
      current=party_bag
      @bag=canonical(current) if @bag && valid?(current)
      FIELDS.each{|kind,ivar|$game_party.instance_variable_set(ivar,old[kind])}
      @depth-=1
    end
  end
  def self.submit(bag,revision=nil)
    return false unless valid?(bag)
    @counter+=1
    req='B'+Time.now.to_i.to_s+rand(1000000).to_s+@counter.to_s
    path=File.join(IPC,revision ? 'guest-bag-update.tsv' : 'guest-bag-offer.tsv')
    File.open(path,'wb') do |f|
      f.puts((revision ? [req,revision,bag[:gold]] : [req,bag[:gold]]).join("\t"))
      {'I'=>:item,'W'=>:weapon,'A'=>:armor}.each do |code,kind|
        bag[kind].keys.sort.each{|id|n=bag[kind][id];f.puts([code,id,n].join("\t")) if n>0}
      end
    end
    @pending=[req,Time.now]
    log('BAG_SENT',revision || 'offer',bag[:gold])
    true
  rescue IOError,SystemCallError
    false
  end
  def self.receipt
    return unless @pending
    req,t=@pending
    begin
      raw=File.open(File.join(IPC,'guest-bag-receipt.tsv'),'rb'){|f|f.read(513)}
      a=raw.to_s.split("\t")
      if a[0]==req && raw[-1,1]=="\n"
        @pending=nil
        @offered=false if a[1]=='rejected'
        log('BAG_RECEIPT',a[1])
        return
      end
    rescue IOError,SystemCallError
    end
    if Time.now-t>5
      @pending=nil;@offered=false
      log('BAG_RECEIPT_TIMEOUT')
    end
  end
  def self.tick
    return if defined?(BS2CoopSolo) && BS2CoopSolo.host_combat_locked?
    return unless $game_party && @depth==0
    state=read_state
    return unless state
    @role=state[:role]
    receipt
    if @role==1
      if !@bag && state[:bag]
        @bag=copy_bag(state[:bag])
        log('HOST_GUEST_BAG_IMPORTED',state[:revision],@bag[:gold])
      end
      if @bag && state[:bag] && !@pending && canonical(@bag)!=state[:bag]
        submit(canonical(@bag),state[:revision])
      end
    end
  rescue StandardError=>e
    log('BAG_TICK_ERROR',e.class,e.message)
  end
  def self.map_tick
    return if defined?(BS2CoopSolo) && BS2CoopSolo.guest_busy?
    state=read_state
    return unless state && state[:role]==2 && defined?(BS2Progress) && BS2Progress.saving_blocked? && BS2Progress.class_ready? && $game_party
    # No bag offer/import until the matching native character is accepted.
    return unless defined?(BS2CoopGuestCharacter) && BS2CoopGuestCharacter.native_identity_ready?(true)
    @role=2
    receipt
    if state[:bag]
      if @guest_revision!=state[:revision] || canonical(party_bag)!=state[:bag]
        apply_party(state[:bag])
        @guest_revision=state[:revision]
        log('GUEST_BAG_APPLIED',@guest_revision,state[:bag][:gold])
      end
    elsif !@offered && !@pending
      @offered=submit(canonical(party_bag))
    end
  rescue StandardError=>e
    log('BAG_MAP_ERROR',e.class,e.message)
  end
end
if defined?(Game_Actor) && Game_Actor.method_defined?(:usable?)
  class Game_Actor
    alias_method :bs2_guest_bag_orig_usable,:usable?
    def usable?(item)
      if BS2CoopGuestInventory.guest_actor?(self)
        return false if item.is_a?(RPG::Item) && !BS2CoopGuestInventory.ready?
        return BS2CoopGuestInventory.with_bag{bs2_guest_bag_orig_usable(item)}
      end
      bs2_guest_bag_orig_usable(item)
    end
  end
end
if defined?(Game_Actor) && Game_Actor.method_defined?(:use_item)
  class Game_Actor
    alias_method :bs2_guest_bag_orig_use_item,:use_item
    def use_item(item)
      if BS2CoopGuestInventory.guest_actor?(self)
        return if item.is_a?(RPG::Item) && !BS2CoopGuestInventory.ready?
        return BS2CoopGuestInventory.with_bag{bs2_guest_bag_orig_use_item(item)}
      end
      bs2_guest_bag_orig_use_item(item)
    end
  end
end
if defined?(Scene_Base) && Scene_Base.method_defined?(:update_basic)
  class Scene_Base
    alias_method :bs2_guest_bag_orig_basic,:update_basic
    def update_basic(*args,&block)
      result=bs2_guest_bag_orig_basic(*args,&block)
      t=(@bs2_guest_bag_ticks||0)+1
      @bs2_guest_bag_ticks=t
      BS2CoopGuestInventory.tick if t%12==1
      result
    end
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update)
  class Scene_Map
    alias_method :bs2_guest_bag_orig_map,:update
    def update(*args,&block)
      result=bs2_guest_bag_orig_map(*args,&block)
      t=(@bs2_guest_bag_map_ticks||0)+1
      @bs2_guest_bag_map_ticks=t
      BS2CoopGuestInventory.map_tick if t%12==1
      result
    end
  end
end
BS2CoopGuestInventory.log('HOOK installed')
