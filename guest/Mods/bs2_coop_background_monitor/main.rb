# encoding: UTF-8
# Optional LOCAL native-update sampler, disabled without marker at boot.
# No game mutation, network activity, native DLL patch, or window control.
module BS2CoopBackgroundMonitor
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  @graphics=0;@map=0;@battle=0;@last=nil;@boot=nil
  def self.enabled?
    File.file?(File.join(ROOT,'background-monitor-on.txt'))
  rescue StandardError
    false
  end
  def self.completed_map;@map+=1;end
  def self.completed_battle;@battle+=1;end
  def self.mode
    scene=defined?(SceneManager) ? SceneManager.scene : nil
    return 'map' if defined?(Scene_Map) && scene.is_a?(Scene_Map)
    return 'battle' if defined?(Scene_Battle) && scene.is_a?(Scene_Battle)
    return 'menu' if defined?(Scene_MenuBase) && scene.is_a?(Scene_MenuBase)
    return 'title' if defined?(Scene_Title) && scene.is_a?(Scene_Title)
    return 'preview' if scene && ['Scene_CoopGuestPreview','Scene_CoopReverseHostPreview'].include?(scene.class.to_s)
    'other'
  rescue StandardError
    'other'
  end
  def self.completed_graphics
    @graphics+=1
    t=Time.now
    return if @last && t>=@last && t-@last<0.5
    @last=t
    # Marker belongs only to this runtime. No actual player name or ID.
    @boot||=(t.to_i.to_s(36)+t.usec.to_s(36)+self.object_id.abs.to_s(36))
    path=File.join(IPC,'engine-heartbeat.tsv')
    values=['BS2BG1',@boot,@graphics,@map,@battle,mode]
    File.open(path,'wb'){|f|f.write(values.join("\t")+"\n")}
  rescue StandardError
    nil
  end
end
if BS2CoopBackgroundMonitor.enabled?
  class << Graphics
    if method_defined?(:update) && !method_defined?(:bs2_bg_monitor_original_graphics_update)
      alias_method :bs2_bg_monitor_original_graphics_update,:update
      def update(*args,&block)
        result=bs2_bg_monitor_original_graphics_update(*args,&block)
        BS2CoopBackgroundMonitor.completed_graphics
        result
      end
    end
  end
  if defined?(Scene_Map) && Scene_Map.method_defined?(:update) && !Scene_Map.method_defined?(:bs2_bg_monitor_original_map_update)
    class Scene_Map
      alias_method :bs2_bg_monitor_original_map_update,:update
      def update(*args,&block)
        result=bs2_bg_monitor_original_map_update(*args,&block)
        BS2CoopBackgroundMonitor.completed_map
        result
      end
    end
  end
  if defined?(Scene_Battle) && Scene_Battle.method_defined?(:update) && !Scene_Battle.method_defined?(:bs2_bg_monitor_original_battle_update)
    class Scene_Battle
      alias_method :bs2_bg_monitor_original_battle_update,:update
      def update(*args,&block)
        result=bs2_bg_monitor_original_battle_update(*args,&block)
        BS2CoopBackgroundMonitor.completed_battle
        result
      end
    end
  end
end
