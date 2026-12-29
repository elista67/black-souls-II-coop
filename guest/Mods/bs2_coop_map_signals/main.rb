# encoding: UTF-8
# Ephemeral map-local co-op signals. No assets, save data or game commands.
module BS2CoopMapSignals
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  LABELS={'here'=>'HERE','danger'=>'DANGER','wait'=>'WAIT'}
  COLORS={'here'=>[66,200,255],'danger'=>[255,92,92],'wait'=>[255,205,105]}
  @last_sent=nil
  def self.enabled?
    now=Time.now
    if !@enabled_stamp || now<@enabled_stamp || now-@enabled_stamp>=0.5
      @enabled_stamp=now
      @enabled=!File.exist?(File.join(ROOT,'signals-off.txt')) && !File.exist?(File.join(IPC,'signals-off.txt'))
    end
    @enabled
  rescue StandardError
    false
  end
  # Only modified F6 is reserved; while disabled even the modifier chord
  # behaves exactly like the pre-existing interaction key.
  def self.capture_key?
    enabled? && (Input.press?(:CTRL) || Input.press?(:SHIFT))
  rescue StandardError
    false
  end
  def self.read_signal(map_id,width,height)
    path=File.join(IPC,'signals.tsv')
    stamp=File.mtime(path)
    age=Time.now-stamp
    return nil if age<0 || age>1.5
    raw=File.open(path,'rb'){|f|f.read(161)}
    return nil unless raw && raw.bytesize<=160 && raw[-1,1]=="\n" && File.mtime(path)==stamp
    rows=raw.split("\n")
    return nil unless rows.length==2
    h=rows[0].split("\t",-1);f=rows[1].split("\t",-1)
    return nil unless h.length==3 && h[0]=='BS2SIGNAL1' && h[1]=='online' && ['1','2'].include?(h[2])
    return nil unless f.length==6 && f[0]=~/\A[0-9]{1,9}\z/ && LABELS.has_key?(f[1])
    return nil unless f[2,4].all?{|v|v =~ /\A[0-9]{1,6}\z/}
    m,x,y,ttl=f[2,4].map{|v|v.to_i}
    return nil unless m==map_id && m>0 && m<=999999 && x<width && y<height && x<=99999 && y<=99999
    return nil unless ttl>=1 && ttl<=8000 && age*1000<ttl
    [f[0],f[1],x,y]
  rescue IOError,SystemCallError,ArgumentError
    nil
  end
  def self.map_ready?(scene)
    return false unless $game_map && $game_player && $game_message
    return false if SceneManager.scene!=scene || $game_message.busy? || $game_map.interpreter.running? || !$game_player.movable?
    return false if defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?
    return false if $game_party && $game_party.in_battle
    true
  rescue StandardError
    false
  end
  def self.send_key(scene)
    return unless Input.trigger?(:F6) && capture_key? && map_ready?(scene)
    now=Time.now
    return if @last_sent && now>=@last_sent && now-@last_sent<2
    ctrl=Input.press?(:CTRL);shift=Input.press?(:SHIFT)
    kind=ctrl && shift ? 'wait' : shift ? 'danger' : 'here'
    # Use accepted position on server; local coordinate is only a race fence.
    m,x,y=$game_map.map_id,$game_player.x,$game_player.y
    return unless m>0 && m<=999999 && x>=0 && x<=$game_map.width-1 && y>=0 && y<=$game_map.height-1 && x<=99999 && y<=99999
    sid=(now.to_i.to_s(36)+now.usec.to_s(36)+rand(2**30).to_s(36))
    path=File.join(IPC,'signal-command.tsv')
    # Bridge bounded-read and complete-newline checks reject a partial write.
    File.open(path,'wb'){|f|f.write(['BS2SIGNAL1',sid,kind,m,x,y].join("\t")+"\n")}
    @last_sent=now
  rescue StandardError
    nil
  end
  def self.dispose(scene)
    s=scene.instance_variable_get(:@bs2_map_signal_sprite)
    if s && !s.disposed?
      bmp=s.bitmap;s.bitmap=nil
      bmp.dispose if bmp && !bmp.disposed?
      s.dispose
    end
    scene.instance_variable_set(:@bs2_map_signal_sprite,nil)
    scene.instance_variable_set(:@bs2_map_signal_key,nil)
  rescue StandardError
    nil
  end
  def self.hide(scene)
    s=scene.instance_variable_get(:@bs2_map_signal_sprite)
    s.visible=false if s && !s.disposed?
  rescue StandardError
    nil
  end
  def self.make_sprite(scene,kind)
    dispose(scene)
    s=Sprite.new;s.visible=false;s.bitmap=Bitmap.new(84,26)
    scene.instance_variable_set(:@bs2_map_signal_sprite,s)
    b=s.bitmap;rgb=COLORS[kind];color=Color.new(rgb[0],rgb[1],rgb[2],255)
    b.fill_rect(0,0,84,21,Color.new(10,12,16,220))
    b.fill_rect(0,0,84,2,color)
    b.font.size=13;b.font.bold=true;b.font.color=color
    b.draw_text(0,2,84,19,LABELS[kind],1)
    b.fill_rect(39,21,6,5,color)
    s.z=215;s.ox=42;s.oy=26
    scene.instance_variable_set(:@bs2_map_signal_key,kind)
    s
  rescue StandardError
    dispose(scene);nil
  end
  def self.update(scene)
    send_key(scene)
    unless enabled? && $game_map && SceneManager.scene==scene
      scene.instance_variable_set(:@bs2_map_signal_data,nil)
      hide(scene);return
    end
    # Every six frames checks freshness/map validity. Position is adjusted
    # every frame for smooth camera scroll; no per-frame bitmap allocation.
    ticks=scene.instance_variable_get(:@bs2_map_signal_ticks).to_i+1
    scene.instance_variable_set(:@bs2_map_signal_ticks,ticks)
    old_map=scene.instance_variable_get(:@bs2_map_signal_map)
    if ticks%6==1 || old_map!=$game_map.map_id
      scene.instance_variable_set(:@bs2_map_signal_map,$game_map.map_id)
      scene.instance_variable_set(:@bs2_map_signal_data,read_signal($game_map.map_id,$game_map.width,$game_map.height))
    end
    data=scene.instance_variable_get(:@bs2_map_signal_data)
    unless data
      hide(scene);return
    end
    s=scene.instance_variable_get(:@bs2_map_signal_sprite)
    s=make_sprite(scene,data[1]) if !s || s.disposed? || scene.instance_variable_get(:@bs2_map_signal_key)!=data[1]
    return unless s
    s.x=($game_map.adjust_x(data[2])*32+16).to_i
    s.y=($game_map.adjust_y(data[3])*32).to_i
    s.visible=s.x>=-42 && s.y>=-26 && s.x<=Graphics.width+42 && s.y<=Graphics.height+26
  rescue StandardError
    hide(scene)
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update) && Scene_Map.method_defined?(:terminate) && !Scene_Map.method_defined?(:bs2_map_signal_original_update)
  class Scene_Map
    alias_method :bs2_map_signal_original_update,:update
    alias_method :bs2_map_signal_original_terminate,:terminate
    def update(*args,&block)
      result=bs2_map_signal_original_update(*args,&block)
      BS2CoopMapSignals.update(self)
      result
    end
    def terminate(*args,&block)
      BS2CoopMapSignals.dispose(self)
      bs2_map_signal_original_terminate(*args,&block)
    end
  end
end
