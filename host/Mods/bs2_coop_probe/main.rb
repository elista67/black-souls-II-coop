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
  def self.tick
    return if defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?
    return if @failed
    @ticks += 1
    return unless @ticks % 6 == 1
    return unless defined?($game_map) && $game_map && defined?($game_player) && $game_player
    row = [$game_map.map_id, $game_player.x, $game_player.y, $game_player.direction].map { |v| Integer(v) }
    return unless row[0] > 0 && row[1] >= 0 && row[2] >= 0 && [2, 4, 6, 8].include?(row[3])
    return if row == @last
    File.open(File.join(ROOT, 'position.tsv'), 'wb') { |f| f.write(row.join("\t") + "\n") }
    log('MAP ' + row.join(' ')) if @last.nil? || @last[0] != row[0]
    @last = row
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
      result
    end
  end
  BS2CoopProbe.log('HOOK Scene_Map.update installed')
else
  BS2CoopProbe.log('HOOK Scene_Map.update skipped')
end
