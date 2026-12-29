# encoding: UTF-8
# Display-only co-op status. No edits to game state, input, or saves.
# Own map actor telemetry expires during battles/menus and while engine is paused.
module BS2CoopPartnerHud
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  TTL=2.0
  STAT_MAX=999999999
  def self.numeric?(value,lo,hi)
    value.is_a?(Integer) && value>=lo && value<=hi
  end
  def self.valid?(row)
    return false unless row.is_a?(Array) && row.length==7
    m,x,y,hp,mhp,mp,mmp=row
    numeric?(m,1,999999) && numeric?(x,0,99999) && numeric?(y,0,99999) &&
      numeric?(mhp,1,STAT_MAX) && numeric?(hp,0,mhp) &&
      numeric?(mmp,0,STAT_MAX) && numeric?(mp,0,mmp)
  end
  # The bridge's mtime is a separate freshness guard against local bridge failure.
  def self.read_state(path=File.join(IPC,'hud-peer.tsv'),now=Time.now)
    age=now-File.mtime(path)
    return nil if age<0 || age>TTL
    raw=File.open(path,'rb'){|f| f.read(257)}
    return nil unless raw && raw.bytesize<=256 && raw[-1,1]=="\n"
    rows=raw.split("\n",-1)
    h=rows.shift.to_s.split("\t",-1)
    return nil unless h.length==3 && h[0]=='BS2HUD1' &&
      ['connecting','online','waiting','offline','stale'].include?(h[1]) &&
      h[2]=~/\A[012]\z/ && rows.pop==''
    role=h[2].to_i
    return nil if role==0 && !['connecting','offline'].include?(h[1])
    return {:role=>role,:status=>h[1],:data=>nil} if h[1]!='online' && rows.empty?
    return nil unless h[1]=='online' && rows.length==1
    fields=rows[0].split("\t",-1)
    return nil unless fields.length==7 && fields.all?{|v| v=~/\A[0-9]{1,9}\z/}
    data=fields.map{|v| v.to_i}
    return nil unless valid?(data)
    {:role=>role,:status=>'online',:data=>data}
  rescue IOError,SystemCallError,ArgumentError
    nil
  end
  def self.capture
    return nil unless $game_map && $game_player && $game_party
    return nil if $game_party.in_battle || $game_player.transfer?
    return nil if defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?
    return nil if defined?(BS2CoopNativePreview) && BS2CoopNativePreview.active?
    actor=$game_party.leader
    return nil unless actor
    # Never present an in-memory guest combat clone as the local host.
    if defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id==actor.id
      return nil
    end
    row=[$game_map.map_id,$game_player.x,$game_player.y,actor.hp,actor.mhp,actor.mp,actor.mmp]
    valid?(row) ? row : nil
  rescue StandardError
    nil
  end
  def self.publish(path=File.join(IPC,'hud-local.tsv'))
    row=capture
    return false unless row
    File.open(path,'wb'){|f| f.write((['BS2HUDLOCAL1']+row).join("\t")+"\n")}
    true
  rescue IOError,SystemCallError
    false
  end
  # All text comes exclusively from this installation's own trusted map
  # data. The peer sends only a bounded numeric map id, never a string/path.
  NAME_CACHE_LIMIT=32
  NAME_READ_INTERVAL=2.0
  @map_infos_loaded=false
  @map_infos=nil
  @remote_names={}
  @remote_order=[]
  @remote_read_at=nil
  def self.clean_name(value)
    return nil unless value.is_a?(String) && value.bytesize<=4096
    name=value.dup
    # Native RGSS3 returns UTF-8 map names. Avoid Encoding constants and
    # unnecessary transcoders (not all Ruby 1.9 runtime pieces are present).
    encoding=name.encoding.to_s
    if encoding=='ASCII-8BIT' || encoding=='US-ASCII'
      name.force_encoding('UTF-8')
    elsif encoding!='UTF-8'
      name=name.encode('UTF-8')
    end
    return nil unless name.valid_encoding?
    # Slice by characters, not bytes or no-block Enumerator methods.
    # Preserve valid native Unicode exactly; normalize only controls.
    name=name[0,128]
    out=''
    name.each_char do |char|
      if char.bytesize==1
        byte=char.getbyte(0)
        char=' ' if byte<32 || byte==127
      end
      out<<char
    end
    out=out.strip
    out.empty? ? nil : out
  rescue StandardError
    nil
  end
  def self.map_infos
    return @map_infos if @map_infos_loaded
    @map_infos_loaded=true
    data=load_data('Data/MapInfos.rvdata2')
    @map_infos=data if data.is_a?(Hash) && data.size<=4096
    @map_infos
  rescue StandardError
    nil
  end
  def self.info_for(map_id)
    infos=map_infos
    infos && infos[map_id]
  end
  def self.info_name(map_id)
    info=info_for(map_id)
    info && info.respond_to?(:name) ? clean_name(info.name) : nil
  rescue StandardError
    nil
  end
  def self.remember_remote(map_id,name)
    @remote_names[map_id]=name
    @remote_order.delete(map_id)
    @remote_order<<map_id
    @remote_names.delete(@remote_order.shift) while @remote_order.length>NAME_CACHE_LIMIT
    name
  end
  def self.remote_name(map_id)
    if @remote_names.has_key?(map_id)
      @remote_order.delete(map_id);@remote_order<<map_id
      return @remote_names[map_id]
    end
    # Require presence in the local MapInfos allowlist before any map read.
    info=info_for(map_id)
    return nil unless info
    now=Time.now
    # Rate-limit arbitrary changing partner map ids; deferred misses show
    # the local editor map name (or number) until the exact map name is read.
    return info_name(map_id) if @remote_read_at && now>=@remote_read_at && now-@remote_read_at<NAME_READ_INTERVAL
    @remote_read_at=now
    name=nil
    begin
      local_map=load_data(sprintf('Data/Map%03d.rvdata2',map_id))
      name=clean_name(local_map.display_name) if local_map && local_map.respond_to?(:display_name)
    rescue StandardError
      name=nil
    end
    remember_remote(map_id,name || info_name(map_id))
  end
  def self.map_name(map_id)
    return 'Map ?' unless numeric?(map_id,1,999999)
    fallback='Map '+map_id.to_s
    if $game_map && $game_map.map_id==map_id
      current=$game_map.respond_to?(:display_name) ? clean_name($game_map.display_name) : nil
      return current || info_name(map_id) || fallback
    end
    remote_name(map_id) || fallback
  rescue StandardError
    fallback || 'Map ?'
  end
  def self.location(data)
    m,x,y=data
    name=map_name(m)
    return [name,'Different map'] unless $game_map && $game_player && $game_map.map_id==m
    return [name,'Distance --'] unless x<$game_map.width && y<$game_map.height
    distance=(x-$game_player.x).abs+(y-$game_player.y).abs
    [name,distance.to_s+' tiles']
  rescue StandardError
    [name || 'Map ?','Distance --']
  end
  # RGSS Bitmap text_size uses the actual selected font and supports Unicode.
  # Only run during repaint, with a pre-bounded name, never each unchanged frame.
  def self.fit_name(bitmap,name,width)
    return name if bitmap.text_size(name).width<=width
    length=name.length
    length-=1 while length>0 && bitmap.text_size(name[0,length]+'...').width>width
    length==0 ? '...' : name[0,length]+'...'
  rescue StandardError
    name.length>10 ? name[0,10]+'...' : name
  end

  class Panel
    WIDTH=212
    HEIGHT=94
    def initialize
      @sensor_ticks=0
      @cached=nil
      @seen=false
      @role=nil
      @sprite=nil
      @last=nil
    end
    def create_sprite
      @sprite=Sprite.new
      @sprite.bitmap=Bitmap.new(WIDTH,HEIGHT)
      @sprite.z=300
      @sprite.visible=false
    end
    def update
      @sensor_ticks+=1
      # Read a small bounded IPC row every 6 frames, report every 30 frames.
      if @sensor_ticks%6==1
        @cached=BS2CoopPartnerHud.read_state
        if @cached
          @seen=true
          @role=@cached[:role] if [1,2].include?(@cached[:role])
        end
      end
      return unless @seen
      state=@cached || {:role=>(@role || 0),:status=>'stale',:data=>nil}
      BS2CoopPartnerHud.publish if @cached && [1,2].include?(@cached[:role]) &&
        @cached[:status]!='connecting' && @sensor_ticks%30==1
      create_sprite unless @sprite && !@sprite.disposed?
      @sprite.x=[Graphics.width-WIDTH-8,0].max
      @sprite.y=40 # below guest's existing F8 indicator
      visible=$game_map && $game_player && $game_message && !$game_message.busy? &&
        !$game_player.transfer? && !$game_party.in_battle
      @sprite.visible=!!visible
      return unless visible
      status=state[:status]
      role=state[:role]
      peer=role==1 ? 'Guest' : (role==2 ? 'Host' : 'Partner')
      online=status=='online'
      label=online ? 'ONLINE' : {'connecting'=>'CONNECTING','offline'=>'OFFLINE',
        'waiting'=>'WAITING','stale'=>'STALE'}[status]
      data=online ? state[:data] : nil
      where=data ? BS2CoopPartnerHud.location(data) : [status=='stale' ? 'No fresh map data' : 'No current map data','Distance --']
      lines=data ? [peer+'  '+label,where[0],where[1],
        'HP '+data[3].to_s+'/'+data[4].to_s,'MP '+data[5].to_s+'/'+data[6].to_s] :
        [peer+'  '+label,where[0],where[1],'HP --','MP --']
      key=[status,lines]
      return if key==@last
      @last=key
      b=@sprite.bitmap
      b.clear
      b.fill_rect(0,0,WIDTH,HEIGHT,Color.new(0,0,0,172))
      b.fill_rect(0,0,3,HEIGHT,online ? Color.new(90,200,130) : Color.new(155,155,155))
      b.font.name=['Arial','VL Gothic']
      b.font.size=15;b.font.bold=true
      b.font.color=online ? Color.new(130,236,163) : Color.new(220,220,220)
      b.draw_text(8,0,WIDTH-16,21,lines[0])
      b.font.bold=false;b.font.size=13;b.font.color=Color.new(225,225,225)
      b.draw_text(8,20,WIDTH-16,17,BS2CoopPartnerHud.fit_name(b,lines[1],WIDTH-16))
      b.font.color=Color.new(185,185,185)
      b.draw_text(8,37,WIDTH-16,17,lines[2])
      b.font.color=Color.new(245,165,165)
      b.draw_text(8,54,WIDTH-16,17,lines[3])
      b.font.color=Color.new(145,190,255)
      b.draw_text(8,72,WIDTH-16,17,lines[4])
    rescue StandardError
      # Rendering must never interrupt the game loop.
      dispose
    end
    def dispose
      if @sprite && !@sprite.disposed?
        bmp=@sprite.bitmap
        @sprite.bitmap=nil
        bmp.dispose if bmp && !bmp.disposed?
        @sprite.dispose
      end
      @sprite=nil
      @last=nil
    rescue StandardError
      @sprite=nil
    end
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update) && Scene_Map.method_defined?(:terminate) &&
    !Scene_Map.method_defined?(:bs2_partner_hud_original_update)
  class Scene_Map
    alias_method :bs2_partner_hud_original_update,:update
    alias_method :bs2_partner_hud_original_terminate,:terminate
    def update(*args,&block)
      result=bs2_partner_hud_original_update(*args,&block)
      begin
        @bs2_partner_hud ||= BS2CoopPartnerHud::Panel.new
        @bs2_partner_hud.update
      rescue StandardError
        nil
      end
      result
    end
    def terminate(*args,&block)
      @bs2_partner_hud.dispose if @bs2_partner_hud
      @bs2_partner_hud=nil
      bs2_partner_hud_original_terminate(*args,&block)
    end
  end
end
