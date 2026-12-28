# encoding: UTF-8
# Experimental map display for BS2 co-op bridge, Ruby 1.9/RGSS3.
# No game assets; peer marker is an original simple bitmap.
module BS2CoopMapView
  ROOT = File.expand_path(File.dirname(__FILE__))
  IPC = File.join(File.dirname(ROOT), 'bs2_coop_probe')
  def self.log(message)
    File.open(File.join(ROOT, 'map-view.log'), 'ab') {|f| f.puts(message)}
  rescue StandardError
    nil
  end
  def self.read_peer(map_id)
    path=File.join(IPC,'peers.tsv')
    return nil if Time.now - File.mtime(path) > 2
    raw=File.open(path,'rb') {|f| f.read(4097)}
    return nil if raw.nil? || raw.bytesize > 4096 || raw[-1,1] != "\n"
    rows=raw.split("\n")
    header=rows.shift.to_s.split("\t")
    return nil unless header.length==4 && header[0]=='BS2COOP1' && header[1]=='online'
    return nil unless header[2] =~ /\A[12]\z/
    me=header[2].to_i
    rows.each do |line|
      fields=line.split("\t")
      next unless fields.length==6 && fields.all? {|v| v =~ /\A[0-9]{1,10}\z/}
      id,m,x,y,d,seq=fields.map {|v| v.to_i}
      next unless [1,2].include?(id) && id != me && m==map_id && [2,4,6,8].include?(d)
      next unless x >= 0 && y >= 0 && x < $game_map.width && y < $game_map.height
      return [id,x,y,d,seq]
    end
    nil
  rescue IOError,SystemCallError,ArgumentError
    nil
  end
  def self.make_sprite(id)
    s=Sprite.new
    s.bitmap=Bitmap.new(32,32)
    s.instance_variable_set(:@bs2_owned_bitmap,true)
    s.bitmap.fill_rect(5,5,22,22,Color.new(0,20,40,230))
    s.bitmap.fill_rect(7,7,18,18,Color.new(35,180,255,255))
    s.bitmap.font.size=12
    s.bitmap.font.color=Color.new(255,255,255,255)
    s.bitmap.draw_text(0,6,32,20,'P'+id.to_s,1)
    s.ox=16;s.oy=30;s.z=99;s.visible=false
    s
  rescue StandardError
    self.dispose(s)
    raise
  end
  def self.make_avatar_sprite(profile)
    return nil unless profile && !profile[:graphic].empty?
    bmp=Cache.character(profile[:graphic])
    big=profile[:graphic].start_with?('$','!$')
    dx=big ? 3 : 12
    dy=big ? 4 : 8
    return nil if bmp.width%dx!=0 || bmp.height%dy!=0
    cw=bmp.width/dx; ch=bmp.height/dy
    return nil if cw<1 || ch<1
    s=Sprite.new
    s.bitmap=bmp
    s.instance_variable_set(:@bs2_owned_bitmap,false)
    s.instance_variable_set(:@bs2_avatar_frame,[cw,ch,big ? 0 : profile[:index]])
    s.ox=cw/2;s.oy=ch;s.z=99;s.visible=false
    s
  rescue StandardError => e
    log('AVATAR_FALLBACK '+e.class.to_s)
    nil
  end
  def self.avatar_frame(sprite,peer)
    f=sprite.instance_variable_get(:@bs2_avatar_frame)
    return unless f
    cw,ch,index=f
    old=sprite.instance_variable_get(:@bs2_avatar_seq)
    if old!=peer[4]
      sprite.instance_variable_set(:@bs2_avatar_seq,peer[4])
      sprite.instance_variable_set(:@bs2_avatar_walk_until,Time.now+0.2)
    end
    until_time=sprite.instance_variable_get(:@bs2_avatar_walk_until)
    pattern=until_time && Time.now<until_time ? peer[4]%3 : 1
    sx=(index%4*3+pattern)*cw
    sy=(index/4*4+(peer[3]-2)/2)*ch
    sprite.src_rect.set(sx,sy,cw,ch)
  end
  def self.dispose(sprite)
    return if sprite.nil? || sprite.disposed?
    bmp=sprite.bitmap
    sprite.bitmap=nil
    bmp.dispose if sprite.instance_variable_get(:@bs2_owned_bitmap) && bmp && !bmp.disposed?
    sprite.dispose
  end
  def self.update(scene)
    update_battle_marker(scene) if $game_map
    update_guest_battle_marker(scene) if $game_map
    return if scene.instance_variable_get(:@bs2_coop_view_failed)
    return unless $game_map && $game_player
    frames=scene.instance_variable_get(:@bs2_coop_view_frames).to_i+1
    scene.instance_variable_set(:@bs2_coop_view_frames,frames)
    prev_map=scene.instance_variable_get(:@bs2_coop_view_map)
    if frames % 6 == 1 || prev_map != $game_map.map_id
      scene.instance_variable_set(:@bs2_coop_view_map,$game_map.map_id)
      peer=read_peer($game_map.map_id)
      old=scene.instance_variable_get(:@bs2_coop_view_peer)
      log('PEER_VISIBLE id='+peer[0].to_s+' map='+$game_map.map_id.to_s) if peer && !old
      log('PEER_HIDDEN') if old && !peer
      scene.instance_variable_set(:@bs2_coop_view_peer,peer)
      profile=peer && defined?(BS2CoopAvatar) ? BS2CoopAvatar.profiles[peer[0]] : nil
      scene.instance_variable_set(:@bs2_coop_view_profile,profile)
    end
    peer=scene.instance_variable_get(:@bs2_coop_view_peer)
    sprite=scene.instance_variable_get(:@bs2_coop_view_sprite)
    unless peer
      sprite.visible=false if sprite && !sprite.disposed?
      return
    end
    profile=scene.instance_variable_get(:@bs2_coop_view_profile)
    key=profile && !profile[:graphic].empty? ? [profile[:graphic],profile[:index]] : nil
    if sprite.nil? || sprite.disposed? || scene.instance_variable_get(:@bs2_coop_graphic_key)!=key
      dispose(sprite)
      sprite=make_avatar_sprite(profile) || make_sprite(peer[0])
      scene.instance_variable_set(:@bs2_coop_view_sprite,sprite)
      scene.instance_variable_set(:@bs2_coop_graphic_key,key)
      log('AVATAR_RENDERED '+peer[0].to_s) if sprite.instance_variable_get(:@bs2_avatar_frame)
    end
    avatar_frame(sprite,peer)
    sprite.x=($game_map.adjust_x(peer[1])*32+16).to_i
    sprite.y=($game_map.adjust_y(peer[2])*32+32).to_i
    sprite.visible=sprite.x>=-32 && sprite.y>=-32 && sprite.x<=Graphics.width+32 && sprite.y<=Graphics.height+32
  rescue StandardError => e
    scene.instance_variable_set(:@bs2_coop_view_failed,true)
    dispose(scene.instance_variable_get(:@bs2_coop_view_sprite)) rescue nil
    log('VIEW_DISABLED '+e.class.to_s+': '+e.message.to_s)
  end
  # Map-only cue for the active battle origin, independent of moving players.
  def self.update_battle_marker(scene)
    marker=scene.instance_variable_get(:@bs2_battle_marker)
    path=File.join(IPC,'battle-observation.tsv')
    if Time.now-File.mtime(path)>2
      marker.visible=false if marker && !marker.disposed?;return
    end
    rows=File.open(path,'rb'){|f|f.read(4097)}.to_s.split("\n")
    h=rows.shift.to_s.split("\t");p=rows.find{|v|v.start_with?("P\t")}.to_s.split("\t")
    valid=h[0]=='BS2OBS1' && h[1]=='online' && h[4]=='active' && p.length==5 && p[1].to_i==$game_map.map_id
    unless valid
      marker.visible=false if marker && !marker.disposed?;return
    end
    if !marker || marker.disposed?
      marker=Sprite.new;marker.bitmap=Bitmap.new(86,28);marker.instance_variable_set(:@bs2_owned_bitmap,true)
      b=marker.bitmap;b.fill_rect(0,0,86,23,Color.new(38,5,8,210));b.font.size=15;b.font.bold=true;b.font.color=Color.new(255,195,90)
      b.draw_text(0,0,86,22,'BATTLE',1);b.fill_rect(40,23,6,5,Color.new(255,150,45));marker.z=210;marker.ox=43;marker.oy=28
      scene.instance_variable_set(:@bs2_battle_marker,marker)
    end
    marker.x=($game_map.adjust_x(p[2].to_i)*32+16).to_i;marker.y=($game_map.adjust_y(p[3].to_i)*32).to_i
    marker.visible=marker.x>=-43 && marker.x<=Graphics.width+43 && marker.y>=-28 && marker.y<=Graphics.height+28
  rescue IOError,SystemCallError
    marker.visible=false if marker && !marker.disposed?
  rescue StandardError=>e
    log('BATTLE_MARKER_ERROR '+e.class.to_s)
  end
  # A separate guest-owned fight is a different marker, not a joinable host fight.
  def self.update_guest_battle_marker(scene)
    marker=scene.instance_variable_get(:@bs2_guest_solo_marker)
    s=defined?(BS2CoopSolo) ? BS2CoopSolo.state : nil
    peer=read_peer($game_map.map_id) if s && s[:role]==1 && s[:phase]=='active' && s[:map]==$game_map.map_id
    unless peer && peer[0]==2
      marker.visible=false if marker && !marker.disposed?;return
    end
    if !marker || marker.disposed?
      marker=Sprite.new;marker.bitmap=Bitmap.new(132,28);marker.instance_variable_set(:@bs2_owned_bitmap,true)
      b=marker.bitmap;b.fill_rect(0,0,132,23,Color.new(4,28,33,210));b.font.size=15;b.font.bold=true;b.font.color=Color.new(120,225,230)
      b.draw_text(0,0,132,22,'GUEST BATTLE',1);b.fill_rect(63,23,6,5,Color.new(95,210,220));marker.z=210;marker.ox=66;marker.oy=28
      scene.instance_variable_set(:@bs2_guest_solo_marker,marker)
    end
    marker.x=($game_map.adjust_x(peer[1])*32+16).to_i;marker.y=($game_map.adjust_y(peer[2])*32).to_i
    marker.visible=marker.x>=-66 && marker.x<=Graphics.width+66 && marker.y>=-28 && marker.y<=Graphics.height+28
  rescue StandardError=>e
    marker.visible=false if marker && !marker.disposed?
    log('GUEST_BATTLE_MARKER_ERROR '+e.class.to_s)
  end
  def self.cleanup(scene)
    dispose(scene.instance_variable_get(:@bs2_coop_view_sprite))
    dispose(scene.instance_variable_get(:@bs2_battle_marker))
    dispose(scene.instance_variable_get(:@bs2_guest_solo_marker))
    scene.instance_variable_set(:@bs2_guest_solo_marker,nil)
    scene.instance_variable_set(:@bs2_battle_marker,nil)
    scene.instance_variable_set(:@bs2_coop_view_sprite,nil)
  rescue StandardError
    nil
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update) && Scene_Map.method_defined?(:terminate) && !Scene_Map.method_defined?(:bs2_coop_map_view_original_update)
  class Scene_Map
    alias_method :bs2_coop_map_view_original_update,:update
    alias_method :bs2_coop_map_view_original_terminate,:terminate
    def update(*args,&block)
      result=bs2_coop_map_view_original_update(*args,&block)
      BS2CoopMapView.update(self)
      result
    end
    def terminate(*args,&block)
      BS2CoopMapView.cleanup(self)
      bs2_coop_map_view_original_terminate(*args,&block)
    end
  end
  BS2CoopMapView.log('HOOK installed')
else
  BS2CoopMapView.log('HOOK skipped: Scene_Map methods unavailable or already hooked')
end

