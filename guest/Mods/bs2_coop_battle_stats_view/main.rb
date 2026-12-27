# encoding: UTF-8
# Read-only display of actual host battle stats; no local damage simulation.
module BS2CoopStatsView
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  @guest_id=nil
  def self.read_file(name,magic)
    path=File.join(IPC,name)
    return nil if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f| f.read(4097)}
    return nil unless raw && raw.bytesize<=4096 && raw[-1,1]=="\n"
    rows=raw.split("\n")
    h=rows.shift.to_s.split("\t")
    return nil unless h[0]==magic && h[1]=='online' && h[2]=='2'
    [h,rows]
  rescue IOError,SystemCallError
    nil
  end
  def self.read_stats
    obs=read_file('battle-observation.tsv','BS2OBS1')
    return nil unless obs && obs[0][4]=='active'
    input=read_file('battle-input.tsv','BS2INPUT1')
    if input && input[0][4]=~/\A[0-9]{1,6}\z/ && input[0][4].to_i>0
      @guest_id=input[0][4].to_i
    end
    stats=read_file('battle-stats.tsv','BS2STATS1')
    return nil unless stats && stats[0].length==4 && stats[0][3]=~/\A[0-9]{1,16}\z/
    rows=[]
    stats[1].each do |line|
      fields=line.split("\t")
      next unless fields.length==9 && ['A','E'].include?(fields[0]) && fields[1..-1].all?{|v| v=~/\A[0-9]{1,9}\z/}
      side=fields[0];id,index,hp,mhp,mp,mmp,tp,ap=fields[1..-1].map{|v|v.to_i}
      next unless id>0 && mhp>0 && hp<=mhp && mp<=mmp && tp<=100 && ap<=1000
      label=side=='A' ? (id==@guest_id ? 'Guest '+id.to_s : 'Actor '+id.to_s) : 'Enemy '+id.to_s+'#'+index.to_s
      rows << [label,hp,mhp,mp,mmp,ap]
    end
    rows.empty? ? nil : rows.first(12)
  end
  def self.dispose(scene)
    s=scene.instance_variable_get(:@bs2_stats_sprite)
    if s && !s.disposed?
      b=s.bitmap;s.bitmap=nil;b.dispose if b && !b.disposed?;s.dispose
    end
    scene.instance_variable_set(:@bs2_stats_sprite,nil)
  rescue StandardError
    nil
  end
  def self.draw(scene,rows)
    s=scene.instance_variable_get(:@bs2_stats_sprite)
    if !s || s.disposed?
      s=Sprite.new
      s.bitmap=Bitmap.new([Graphics.width-16,380].min,[Graphics.height-120,260].min)
      s.x=8;s.y=110;s.z=350
      scene.instance_variable_set(:@bs2_stats_sprite,s)
    end
    b=s.bitmap;b.clear
    b.fill_rect(0,0,b.width,b.height,Color.new(0,10,20,225))
    b.font.color=Color.new(255,255,255,255)
    b.font.size=16
    b.draw_text(8,0,b.width-12,22,'HOST ATB | live stats')
    rows.each_with_index do |row,i|
      y=23+i*19
      break if y+18>b.height
      label,hp,mhp,mp,mmp,ap=row
      text=label+' HP '+hp.to_s+'/'+mhp.to_s+' MP '+mp.to_s+'/'+mmp.to_s+' AP '+(ap/10).to_s+'%'
      b.draw_text(8,y,b.width-12,19,text)
    end
    File.open(File.join(ROOT,'stats-view.log'),'ab'){|f|f.puts('STATS_VISIBLE '+rows.length.to_s)}
  rescue StandardError => e
    dispose(scene)
    File.open(File.join(ROOT,'stats-view.log'),'ab'){|f|f.puts('STATS_ERROR '+e.class.to_s)}
  end
  def self.update(scene)
    ticks=scene.instance_variable_get(:@bs2_stats_ticks).to_i+1
    scene.instance_variable_set(:@bs2_stats_ticks,ticks)
    return unless ticks%6==1
    rows=read_stats
    if !rows
      dispose(scene)
      scene.instance_variable_set(:@bs2_stats_previous,nil)
      return
    end
    if rows!=scene.instance_variable_get(:@bs2_stats_previous) || scene.instance_variable_get(:@bs2_stats_sprite).nil?
      draw(scene,rows)
      scene.instance_variable_set(:@bs2_stats_previous,rows)
    end
  rescue StandardError
    dispose(scene)
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update) && Scene_Map.method_defined?(:terminate)
  class Scene_Map
    alias_method :bs2_stats_view_orig_update,:update
    alias_method :bs2_stats_view_orig_terminate,:terminate
    def update(*args,&block)
      result=bs2_stats_view_orig_update(*args,&block)
      BS2CoopStatsView.update(self)
      result
    end
    def terminate(*args,&block)
      BS2CoopStatsView.dispose(self)
      bs2_stats_view_orig_terminate(*args,&block)
    end
  end
end
