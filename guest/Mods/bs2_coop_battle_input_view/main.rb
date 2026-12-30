# encoding: UTF-8
# Experimental UI/IPC only: this lets a guest choose a host-offered action.
# It does not execute an action or calculate damage inside either game.
module BS2CoopInputView
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  @counter=0
  @pending=nil
  def self.log(*values)
    File.open(File.join(ROOT,'battle-input-view.log'),'ab') {|f| f.puts(values.join(' '))}
  rescue StandardError
    nil
  end
  def self.read_state
    p=File.join(IPC,'battle-input.tsv')
    return nil if Time.now-File.mtime(p)>2
    raw=File.open(p,'rb'){|f| f.read(4097)}
    return nil unless raw && raw.bytesize<=4096 && raw[-1,1]=="\n"
    lines=raw.split("\n")
    h=lines.shift.to_s.split("\t")
    return nil unless h.length==7 && h[0]=='BS2INPUT1' && h[1]=='online'
    return nil unless h[2]=='2' && h[3]=~/\A[0-9]{1,16}\z/ && h[4]=~/\A[0-9]{1,6}\z/
    return nil unless ['waiting','selected'].include?(h[5]) && ['0','1'].include?(h[6])
    id=h[3].to_i;actor=h[4].to_i
    return nil unless id>0 && actor>0
    roster_seq=nil;markers=lines.select{|line|line.start_with?("T\t")}
    unless markers.empty?
      return nil unless markers.length==1
      mark=markers[0].split("\t")
      return nil unless mark.length==2 && mark[1]=~/\A[0-9]{1,16}\z/ && mark[1].to_i>0
      roster_seq=mark[1].to_i
    end
    choices=[];counts={}
    lines.each do |line|
      fields=line.split("\t")
      next unless [4,5].include?(fields.length) && fields[0]=='O' && ['skill','item','escape'].include?(fields[1]) && fields[2]=~/\A[0-9]{1,6}\z/
      if fields.length==5
        next unless fields[1]=='item' && fields[4]=~/\A[0-9]{1,6}\z/ && fields[4].to_i>0
        counts[fields[2].to_i]=fields[4].to_i
      end
      targets=fields[3].split(',')
      next unless targets.length<=8 && targets.all?{|t| t=~/\A-?[0-9]{1,2}\z/ && (-1..63).include?(t.to_i)}
      targets.each{|t| choices << [fields[1],fields[2].to_i,t.to_i] }
    end
    return nil if choices.empty? || choices.length>512
    {:id=>id,:actor=>actor,:phase=>h[5],:paused=>h[6]=='1',:choices=>choices,:item_counts=>counts,:roster_seq=>roster_seq}
  rescue IOError,SystemCallError,ArgumentError
    nil
  end
  def self.receipt
    return unless @pending
    p=File.join(IPC,'receipt.tsv')
    raw=File.open(p,'rb'){|f| f.read(513)}
    return if !raw || raw.bytesize>512 || raw[-1,1]!="\n"
    a=raw.strip.split("\t")
    return unless a[0]==@pending
    log('RECEIPT',a[1])
    @pending=nil
    a[1]
  rescue IOError,SystemCallError
    nil
  end
  def self.send_choice(state,choice)
    return false if @pending || state[:paused] || state[:phase]!='waiting'
    return false if defined?(BS2CoopNativePreview) && !BS2CoopNativePreview.guest_input_alive?(state[:actor],state[:roster_seq])
    @counter+=1
    req='G'+Time.now.to_i.to_s+rand(1000000).to_s+@counter.to_s
    row=[req,'battle_input_choose',state[:id],choice[0],choice[1],choice[2]].join("\t")+"\n"
    p=File.join(IPC,'command.tsv')
    File.open(p,'wb'){|f| f.write(row)}
    @pending=req
    log('CHOICE',state[:id],choice[0],choice[1],choice[2])
    true
  rescue IOError,SystemCallError
    false
  end
  def self.dispose(scene)
    sprite=scene.instance_variable_get(:@bs2_input_overlay)
    if sprite && !sprite.disposed?
      b=sprite.bitmap
      sprite.bitmap=nil
      b.dispose if b && !b.disposed?
      sprite.dispose
    end
    scene.instance_variable_set(:@bs2_input_overlay,nil)
  rescue StandardError
    nil
  end
  def self.redraw(scene,state,index)
    sprite=scene.instance_variable_get(:@bs2_input_overlay)
    if sprite.nil? || sprite.disposed?
      sprite=Sprite.new
      sprite.bitmap=Bitmap.new([Graphics.width-16,380].min,94)
      sprite.x=8;sprite.y=8;sprite.z=400
      scene.instance_variable_set(:@bs2_input_overlay,sprite)
    end
    bmp=sprite.bitmap
    bmp.clear
    bmp.fill_rect(0,0,bmp.width,bmp.height,Color.new(0,16,30,225))
    bmp.font.size=17
    bmp.font.color=Color.new(255,255,255,255)
    bmp.draw_text(8,3,bmp.width-16,23,'CO-OP TEST | Guest action')
    choice=state[:choices][index]
    label=choice[0]+' '+choice[1].to_s+' | target '+choice[2].to_s
    bmp.draw_text(8,27,bmp.width-16,25,label)
    msg=state[:paused] ? 'Paused: peer offline' : (state[:phase]=='selected' ? 'Action sent to host' : 'F5: next  F6: choose')
    bmp.draw_text(8,55,bmp.width-16,25,msg)
  end
  def self.update(scene)
    return if scene.instance_variable_get(:@bs2_input_view_failed)
    receipt
    state=read_state
    if !state
      dispose(scene)
      scene.instance_variable_set(:@bs2_input_view_id,nil)
      return
    end
    oldid=scene.instance_variable_get(:@bs2_input_view_id)
    index=scene.instance_variable_get(:@bs2_input_view_index).to_i
    if oldid!=state[:id]
      index=0
      scene.instance_variable_set(:@bs2_input_view_id,state[:id])
      log('INPUT_VISIBLE',state[:id],state[:actor])
    end
    index=0 if index>=state[:choices].length
    if state[:phase]=='waiting' && !state[:paused]
      index=(index+1)%state[:choices].length if Input.trigger?(:F5)
      send_choice(state,state[:choices][index]) if Input.trigger?(:F6)
    end
    scene.instance_variable_set(:@bs2_input_view_index,index)
    old=scene.instance_variable_get(:@bs2_input_view_render)
    render=[state[:id],state[:phase],state[:paused],index,state[:choices]]
    if old!=render || scene.instance_variable_get(:@bs2_input_overlay).nil?
      redraw(scene,state,index)
      scene.instance_variable_set(:@bs2_input_view_render,render)
    end
  rescue StandardError => e
    scene.instance_variable_set(:@bs2_input_view_failed,true)
    dispose(scene)
    log('DISABLED',e.class,e.message)
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update) && Scene_Map.method_defined?(:terminate)
  class Scene_Map
    alias_method :bs2_input_view_original_update,:update
    alias_method :bs2_input_view_original_terminate,:terminate
    def update(*args,&block)
      result=bs2_input_view_original_update(*args,&block)
      BS2CoopInputView.update(self)
      result
    end
    def terminate(*args,&block)
      BS2CoopInputView.dispose(self)
      bs2_input_view_original_terminate(*args,&block)
    end
  end
  BS2CoopInputView.log('HOOK installed')
end
