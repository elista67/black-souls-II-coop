# encoding: UTF-8
# Player avatar metadata only. Uses local game actor/character data.
module BS2CoopAvatar
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  @last=nil
  def self.safe(value,graphic=false)
    s=value.to_s.encode('UTF-8',:invalid=>:replace,:undef=>:replace).gsub(/[[:cntrl:]]/,'')
    s=s[0,s.length-1] while s.bytesize>40 && s.length>0
    return '' if graphic && (s.include?('/') || s.include?("\\") || s.include?(':') || s.include?('..'))
    s
  rescue StandardError
    ''
  end
  def self.emit
    return if defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?
    return unless $game_party && $game_player
    return unless defined?(BS2Progress) && BS2Progress.class_ready?
    actor=$game_party.leader
    return unless actor && actor.respond_to?(:id) && actor.id>0
    name=safe(actor.name)
    graphic=safe($game_player.character_name,true)
    index=$game_player.character_index.to_i
    klass=actor.class_id.to_i
    level=actor.level.to_i
    return unless klass>0 && level>0 && (0..7).include?(index)
    row=['BS2AVATAR1',actor.id,klass,level,name.unpack('H*')[0],graphic.unpack('H*')[0],index].join("\t")+"\n"
    return if row==@last
    File.open(File.join(IPC,'avatar.tsv'),'wb'){|f|f.write(row)}
    @last=row
  rescue StandardError
    nil
  end
  def self.decode_hex(value)
    return nil unless value && value.length<=80 && value.length%2==0 && value=~/\A[0-9a-f]*\z/i
    s=[value].pack('H*').force_encoding('UTF-8')
    return nil unless s.valid_encoding?
    s
  rescue StandardError
    nil
  end
  def self.profiles
    path=File.join(IPC,'avatars.tsv')
    return {} if Time.now-File.mtime(path)>2
    raw=File.open(path,'rb'){|f|f.read(4097)}
    return {} unless raw && raw.bytesize<=4096 && raw[-1,1]=="\n"
    rows=raw.split("\n")
    h=rows.shift.to_s.split("\t")
    return {} unless h.length==3 && h[0]=='BS2AVATARS1' && h[1]=='online'
    result={}
    rows.each do |line|
      a=line.split("\t",-1)
      next unless a.length==7 && [a[0],a[1],a[2],a[3],a[6]].all?{|v|v=~/\A[0-9]{1,6}\z/}
      id,actor,klass,level,index=[a[0],a[1],a[2],a[3],a[6]].map{|v|v.to_i}
      next unless [1,2].include?(id) && actor>0 && klass>0 && level>0 && (0..7).include?(index)
      name=decode_hex(a[4]);graphic=decode_hex(a[5])
      next if name.nil? || graphic.nil? || safe(graphic,true)!=graphic
      result[id]={:actor=>actor,:class_id=>klass,:level=>level,:name=>name,:graphic=>graphic,:index=>index}
    end
    result
  rescue IOError,SystemCallError,ArgumentError
    {}
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update)
  class Scene_Map
    alias_method :bs2_avatar_orig_update,:update
    def update(*args,&block)
      result=bs2_avatar_orig_update(*args,&block)
      @bs2_avatar_ticks=(@bs2_avatar_ticks || 0)+1
      BS2CoopAvatar.emit if @bs2_avatar_ticks%15==1
      result
    end
  end
end
