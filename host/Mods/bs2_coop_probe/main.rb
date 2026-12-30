# encoding: UTF-8
module BS2CoopProbe
  ROOT = File.expand_path(File.dirname(__FILE__))
  @last = nil
  @ticks = 0
  @failed = false
  def self.log(message)
    File.open(File.join(ROOT, 'probe.log'), 'ab') { |f| f.puts(message) }
  rescue StandardError
    nil
  end
  def self.has(klass, name)
    klass && (klass.method_defined?(name) || klass.private_method_defined?(name))
  end
  def self.start
    log('BOOT ruby=' + RUBY_VERSION)
    log('Scene_Map.update=' + (!!has(defined?(Scene_Map) && Scene_Map, :update)).to_s)
    log('Game_Map.map_id=' + (!!has(defined?(Game_Map) && Game_Map, :map_id)).to_s)
    [:x, :y, :direction].each do |method|
      log('Game_Player.' + method.to_s + '=' + (!!has(defined?(Game_Player) && Game_Player, method)).to_s)
    end
    log('DataManager=' + (!!defined?(DataManager)).to_s)
    log('Scene_Battle=' + (!!defined?(Scene_Battle)).to_s)
  end
  # Fail closed if a native predicate or any synchronization state is
  # unavailable. Never run this reporter outside an active map update.
  def self.checkpoint_local_idle?
    return false unless defined?(SceneManager) && SceneManager.scene_is?(Scene_Map) && !SceneManager.scene.send(:scene_changing?)
    return false unless defined?(BS2Progress) && BS2Progress.safe_map? && !BS2Progress.instance_variable_get(:@disabled) && !BS2Progress.instance_variable_get(:@pending)
    return false unless $game_party && !$game_party.in_battle && $game_party.leader && $game_party.leader.hp>0
    return false if $game_player.moving? || $game_player.jumping? || $game_player.move_route_forcing
    true
  rescue StandardError
    false
  end
  def self.checkpoint_idle?(allow_missing_peer=false)
    return false unless checkpoint_local_idle?
    return false if $game_map.events.values.any?{|event|event.starting}
    s=BS2Progress.read_state
    return false unless s && [1,2].include?(s[:role])
    return false if allow_missing_peer && s[:role]!=1
    return false unless defined?(BS2CoopSolo)
    solo=BS2CoopSolo.state
    return false unless solo && solo[:role]==s[:role] && solo[:phase]=='idle'
    return false if BS2CoopSolo.host_locked? || BS2CoopSolo.guest_busy?
    return false if defined?(BS2CoopHostDeath) && BS2CoopHostDeath.busy?
    return false if defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.battle_active?
    return false if defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?
    return false if defined?(BS2CoopReverseHostJoin) && BS2CoopReverseHostJoin.busy?
    return false if defined?(BS2CoopReverseOwner) && BS2CoopReverseOwner.active?
    return false if defined?(BS2CoopNativePreview) && BS2CoopNativePreview.active?
    return false unless defined?(BS2CoopEventInteraction) && defined?(BS2CoopDialogue) && defined?(BS2CoopGuestInventory) && defined?(BS2CoopGuestCharacter)
    event=BS2CoopEventInteraction.state;dialogue=BS2CoopDialogue.read_state
    return false unless event && dialogue && event[:role]==s[:role] && dialogue[:role]==s[:role] && !event[:intent] && !dialogue[:active] && !BS2CoopDialogue.mirroring?
    return false if [BS2CoopEventInteraction,BS2CoopDialogue,BS2CoopGuestInventory,BS2CoopGuestCharacter].any?{|mod|mod.instance_variable_get(:@pending)}
    return false if BS2CoopEventInteraction.instance_variable_get(:@wait_battle_until)
    story_until=BS2CoopEventInteraction.instance_variable_get(:@story_until)
    return false if story_until && Time.now<story_until
    bag=BS2CoopGuestInventory.read_state;character=BS2CoopGuestCharacter.read_state
    return false unless bag && character && bag[:role]==s[:role] && character[:role]==s[:role] && bag[:bag] && character[:character] && character[:character][:hp]>0 && !character[:equip_request]
    if s[:role]==1
      return false unless defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id && (BS2CoopGuestSlot.peer_ready? || allow_missing_peer)
      raw_bag=BS2CoopGuestInventory.export
      return false unless raw_bag && BS2CoopGuestInventory.canonical(raw_bag)==bag[:bag] && BS2CoopGuestCharacter.export==character[:character]
    else
      return false unless BS2Progress.saving_blocked?
      return false unless BS2CoopGuestInventory.canonical(BS2CoopGuestInventory.party_bag)==bag[:bag] &&
        BS2CoopGuestCharacter.capture($game_party.leader,$game_party.leader.id)==character[:character]
    end
    true
  rescue StandardError
    false
  end
  def self.checkpoint_monitor?
    return false unless ENV['BS2_COOP_IDLE_REPORTING']=='1'
    # Launcher cleared the marker; the bridge sets an exact flag BEFORE it
    # releases the game-launch gate. Cache it for this one game process.
    return @checkpoint_monitor unless @checkpoint_monitor.nil?
    raw=File.open(File.join(ROOT,'checkpoint-monitor.tsv'),'rb'){|f|f.read(64)}
    @checkpoint_monitor=(raw=="BS2CHECKPOINTMONITOR1\ton\n")
  rescue StandardError
    false
  end
  def self.checkpoint_tick
    return unless checkpoint_monitor?
    # Never perform the multiple bounded IPC reads each frame. Invalidate
    # immediately on a local busy transition; otherwise poll four times/s.
    return report_checkpoint_idle(false) unless checkpoint_local_idle?
    now=Time.now
    return if @checkpoint_at && now-@checkpoint_at>=0 && now-@checkpoint_at<0.25
    report_checkpoint_idle(checkpoint_idle?)
  rescue StandardError
    report_checkpoint_idle(false)
  end
  def self.report_checkpoint_idle(idle)
    return unless checkpoint_monitor?
    now=Time.now
    return if @checkpoint_idle==idle && @checkpoint_at && now-@checkpoint_at>=0 && now-@checkpoint_at<0.25
    @checkpoint_idle=idle;@checkpoint_at=now
    @checkpoint_seq=(@checkpoint_seq||0)+1
    # The bridge reads this exact bounded row once per native sequence.
    File.open(File.join(ROOT,'checkpoint-idle.tsv'),'wb'){|f|f.puts(['BS2CHECKPOINTIDLE1',@checkpoint_seq,idle ? 1 : 0].join("\t"))}
  rescue StandardError
    nil
  end
  def self.tick
    return if defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?
    return if @failed
    @ticks += 1
    return unless @ticks % 6 == 1
    return unless defined?($game_map) && $game_map && defined?($game_player) && $game_player
    return if $game_player.transfer?
    row = [$game_map.map_id, $game_player.x, $game_player.y, $game_player.direction].map { |v| Integer(v) }
    return unless row[0] > 0 && row[1] >= 0 && row[2] >= 0 && [2, 4, 6, 8].include?(row[3])
    # A resumed bridge needs current native confirmation even if the actor
    # remains still. Rewriting the same row does not send new movement.
    return if row == @last && @ticks%30!=1
    File.open(File.join(ROOT, 'position.tsv'), 'wb') { |f| f.write(row.join("\t") + "\n") }
    log('MAP ' + row.join(' ')) if @last.nil? || @last[0] != row[0]
    @last = row
  rescue IOError,SystemCallError
    # Retry a transient sharing violation on the next native frame.
    nil
  rescue StandardError => e
    @failed = true
    log('PROBE_DISABLED ' + e.class.to_s)
  end
end
BS2CoopProbe.start
if defined?(Scene_Map) && Scene_Map.method_defined?(:update) && !Scene_Map.method_defined?(:bs2_coop_probe_original_update)
  class Scene_Map
    alias_method :bs2_coop_probe_original_update, :update
    def update(*args, &block)
      result = bs2_coop_probe_original_update(*args, &block)
      BS2CoopProbe.tick
      BS2CoopProbe.checkpoint_tick
      result
    end
  end
  if Scene_Map.method_defined?(:terminate)
    class Scene_Map
      alias_method :bs2_checkpoint_idle_orig_terminate,:terminate
      def terminate(*args,&block)
        BS2CoopProbe.report_checkpoint_idle(false)
        bs2_checkpoint_idle_orig_terminate(*args,&block)
      end
    end
  end
  BS2CoopProbe.log('HOOK Scene_Map.update installed')
else
  BS2CoopProbe.log('HOOK Scene_Map.update skipped')
end
