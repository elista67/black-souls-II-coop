# encoding: UTF-8
# Independent random loot, equal gold. Original host drop roll unchanged;
# guest receives a second original-engine roll into the separate bag.
module BS2CoopRewards
  ROOT=File.expand_path(File.dirname(__FILE__))
  @recording=nil;@awarded={};@entries=[];@gold=0;@enabled=false
  def self.log(*v)
    File.open(File.join(ROOT,'rewards.log'),'ab'){|f|f.puts(v.join(' '))}
  rescue StandardError
    nil
  end
  def self.begin_battle
    @recording=nil;@awarded={};@entries=[];@gold=0
    id=defined?(BS2CoopGuestSlot) ? BS2CoopGuestSlot.guest_id : nil
    @enabled=!!(id && $game_party && $game_party.battle_members.any?{|a|a.id==id} &&
      defined?(BS2CoopGuestInventory) && BS2CoopGuestInventory.ready?)
    log('REWARD_BATTLE',@enabled)
  end
  def self.record_gold(amount)
    @gold+=amount if @recording==:gold && amount.is_a?(Integer) && amount>0
  end
  def self.record_item(item,amount)
    return unless @recording==:items && item && amount.is_a?(Integer) && amount>0
    return unless item.is_a?(RPG::Item) || item.is_a?(RPG::Weapon) || item.is_a?(RPG::Armor)
    @entries<<[item,amount]
  end
  def self.capture(kind)
    participating=defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.battle_active? ? BS2CoopGuestSlot.participating? : @enabled
    return yield unless participating && defined?(BS2CoopGuestInventory) && BS2CoopGuestInventory.ready? && !@awarded[kind] && @recording.nil?
    if BS2CoopGuestSlot.host_left?
      @awarded[kind]=true
      log('GUEST_SOLO_REWARD',kind)
      return BS2CoopGuestInventory.with_bag{yield}
    end
    @recording=kind
    @gold=0 if kind==:gold
    @entries=[] if kind==:items
    success=false
    begin
      result=yield
      success=true
    ensure
      @recording=nil
    end
    if success
      @awarded[kind]=true
      if kind==:gold
        gold=@gold
        BS2CoopGuestInventory.with_bag{$game_party.gain_gold(gold)} if gold>0
        log('EQUAL_GOLD',gold)
      else
        host_rows=@entries.dup
        guest_rows=$game_troop.make_drop_items.select{|item|item.is_a?(RPG::Item) || item.is_a?(RPG::Weapon) || item.is_a?(RPG::Armor)}
        BS2CoopGuestInventory.with_bag do
          guest_rows.each{|item|$game_party.gain_item(item,1)}
        end
        log('HOST_LOOT',host_rows.map{|v|[v[0].class.to_s,v[0].id,v[1]].join(':')}.join(','))
        log('GUEST_RANDOM_LOOT',guest_rows.map{|v|[v.class.to_s,v.id].join(':')}.join(','))
      end
    end
    result
  end
end
if defined?(Game_Party)
  class Game_Party
    if method_defined?(:gain_gold)
      alias_method :bs2_equal_reward_orig_gold,:gain_gold
      def gain_gold(amount)
        result=bs2_equal_reward_orig_gold(amount)
        BS2CoopRewards.record_gold(amount) if equal?($game_party)
        result
      end
    end
    if method_defined?(:gain_item)
      alias_method :bs2_equal_reward_orig_item,:gain_item
      def gain_item(item,amount,*args,&block)
        result=bs2_equal_reward_orig_item(item,amount,*args,&block)
        BS2CoopRewards.record_item(item,amount) if equal?($game_party)
        result
      end
    end
  end
end
if defined?(BattleManager)
  singleton=class << BattleManager;self;end
  if BattleManager.respond_to?(:battle_start)
    singleton.class_eval do
      alias_method :bs2_equal_reward_orig_start,:battle_start
      def battle_start(*args,&block)
        BS2CoopRewards.begin_battle
        bs2_equal_reward_orig_start(*args,&block)
      end
    end
  end
  if BattleManager.respond_to?(:gain_gold)
    singleton.class_eval do
      alias_method :bs2_equal_rewards_gold,:gain_gold
      def gain_gold(*args,&block)
        BS2CoopRewards.capture(:gold){bs2_equal_rewards_gold(*args,&block)}
      end
    end
  end
  if BattleManager.respond_to?(:gain_drop_items)
    singleton.class_eval do
      alias_method :bs2_equal_rewards_items,:gain_drop_items
      def gain_drop_items(*args,&block)
        BS2CoopRewards.capture(:items){bs2_equal_rewards_items(*args,&block)}
      end
    end
  end
end
BS2CoopRewards.log('HOOK installed')

# A distant guest is not awarded reserve-party experience for the host's solo battle.
if defined?(Game_Actor) && Game_Actor.method_defined?(:gain_exp)
  class Game_Actor
    alias_method :bs2_proximity_orig_gain_exp,:gain_exp
    def gain_exp(*args,&block)
      if defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.battle_active?
        return if id==BS2CoopGuestSlot.guest_id && !BS2CoopGuestSlot.participating?
        return if id!=BS2CoopGuestSlot.guest_id && BS2CoopGuestSlot.host_left?
      end
      bs2_proximity_orig_gain_exp(*args,&block)
    end
  end
end
