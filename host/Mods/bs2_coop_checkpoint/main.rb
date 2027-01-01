# encoding: UTF-8
# Separate, local-only cooperative checkpoint. Never overwrite ordinary saves.
module BS2CoopCheckpoint
  ROOT=File.expand_path(File.dirname(__FILE__))
  MAGIC='BS2COOP_CHECKPOINT1'
  FULL_MAGIC='BS2COOP_CHECKPOINT2'
  LEGACY_PATCHED='cd567d0adf19f2bc90f69ee322ab9ed4a6b6e96dd323b215e7e0fcd8432d2182'
  LEGACY_ORIGINAL='7300a583afbf5227b634575de83abfb4c11d6e0105c6581755a4ea919c9d633b'
  FULL_PATCHED='eab89a58fa33853c4f14c72d89bb4608ed2b34905fc7f687ba8562ef236b29a9'
  FULL_ORIGINAL='ed833c944fa3868c17182b6f88ac95b3fe2702ff6aaa4ad4918b6b2946122f61'
  FULL_SESSION='37940f727484c8a43ce98473889293944098af583bcca04660cea01a04421689'
  FULL_REVERSE_SESSION='40677c90961dbd3ca3f7387babbc4e6314c5c27f89332facf290786cf28014e8'
  def self.full_engine_header(binding)
    (['BS2COOPENGINE2']+binding).join("\t")+"\n"
  end
  def self.archive_info_witness(info)
    raise 'unsafe archive path' unless info.file? && !info.symlink? && info.nlink==1 && info.size>0 && info.size<=1024*1024*1024
    [info.size,info.mtime,info.ctime,info.dev,info.ino,info.nlink]
  end
  def self.archive_witness(path)
    archive_info_witness(File.lstat(path))
  end
  def self.archive_cross_identity(witness)
    # Windows pathname and open handle may use distinct ctime semantics.
    witness[0,2]+witness[3,3]
  end
  def self.archive_digest(path,api,witness)
    raise 'archive changed before SHA256' unless archive_witness(path)==witness
    provider=0;hash=0
    provbuf=[0].pack('V');hashbuf=[0].pack('V')
    raise 'CryptAcquireContextA failed' if api[:acquire].call(provbuf,0,0,24,-268435392)==0
    provider=provbuf.unpack('l')[0]
    raise 'invalid provider handle' if provider==0
    raise 'CryptCreateHash failed' if api[:create].call(provider,0x800c,0,0,hashbuf)==0
    hash=hashbuf.unpack('l')[0]
    raise 'invalid hash handle' if hash==0
    File.open(path,'rb') do |f|
      handle_witness=archive_info_witness(f.stat)
      raise 'archive handle changed before SHA256' unless archive_cross_identity(handle_witness)==archive_cross_identity(witness)
      remaining=witness[0]
      while remaining>0
        chunk=f.read([262144,remaining].min)
        raise 'archive shortened during SHA256' unless chunk && chunk.bytesize>0
        raise 'archive grew during SHA256' if chunk.bytesize>remaining
        raise 'CryptHashData failed' if api[:data].call(hash,chunk,chunk.bytesize,0)==0
        remaining-=chunk.bytesize
      end
      extra=f.read(1)
      raise 'archive grew during SHA256' if extra && !extra.empty?
      raise 'archive handle changed during SHA256' unless archive_info_witness(f.stat)==handle_witness
    end
    raise 'archive changed during SHA256' unless archive_witness(path)==witness
    result="\0"*32;size=[32].pack('V')
    raise 'CryptGetHashParam failed' if api[:result].call(hash,2,result,size,0)==0
    raise 'wrong SHA256 result size' unless size.unpack('V')[0]==32
    result.unpack('H*')[0]
  ensure
    api[:destroy].call(hash) if api && hash && hash!=0
    api[:release].call(provider,0) if api && provider && provider!=0
  end
  def self.verified_checkpoint_binding(dir)
    profile=ENV['BS2_COOP_BUILD_PROFILE']
    profile='legacy_17' if !profile || profile.empty?
    full=profile=='full_1_4'
    raise 'unknown checkpoint build profile' unless full || profile=='legacy_17'
    base=File.basename(dir)
    root=File.dirname(File.dirname(ROOT))
    patched=File.join(root,'Game.rgss3a');backup=File.join(root,'Game.rgss3a.original.bak')
    reverse=ENV['BS2_REVERSE_JOIN_PRIVATE']=='1'
    if full
      session=reverse ? FULL_REVERSE_SESSION : FULL_SESSION
      expected_dir=reverse ? 'checkpoints-full_1_4-reverse' : 'checkpoints-full_1_4'
      raise 'full profile checkpoint directory mismatch' unless base==expected_dir
      raise 'full profile metadata mismatch' unless defined?(BS2BuildProfile) && BS2BuildProfile.full? &&
        ENV['BS2_COOP_BUILD_ARCHIVE_SHA']==FULL_PATCHED && ENV['BS2_COOP_BUILD_ORIGINAL_SHA']==FULL_ORIGINAL &&
        ENV['BS2_COOP_SESSION_BUILD_ID']==session
      binding=[profile,FULL_ORIGINAL,FULL_PATCHED,session]
      expected=[FULL_PATCHED,FULL_ORIGINAL]
    else
      raise 'full profile directory in legacy runtime' if base.start_with?('checkpoints-full_1_4')
      raise 'full profile in legacy runtime' if defined?(BS2BuildProfile) && BS2BuildProfile.full?
      binding=nil
      expected=[LEGACY_PATCHED,File.exist?(backup) ? LEGACY_ORIGINAL : nil]
    end
    witnesses=[archive_witness(patched),expected[1] ? archive_witness(backup) : nil]
    key=[binding,witnesses,expected]
    unless @archive_binding_witness==key
      api=windows_functions
      actual=[archive_digest(patched,api,witnesses[0]),expected[1] ? archive_digest(backup,api,witnesses[1]) : nil]
      raise 'archive pair changed during verification' unless witnesses==[archive_witness(patched),expected[1] ? archive_witness(backup) : nil]
      raise 'actual game archive profile mismatch' unless actual==expected
      @archive_binding_witness=key
    end
    binding
  end
  def self.verify_full_metadata(dir,gen,binding)
    digest=ENV['BS2_COOP_RESUME_META_SHA256']
    raise 'missing full metadata proof' unless digest && digest=~/\A[0-9a-f]{64}\z/
    path=File.join(dir,gen+'.tsv')
    info=File.lstat(path)
    raise 'unsafe full metadata file' unless info.file? && !info.symlink? && info.nlink==1
    raw=File.open(path,'rb'){|f|f.read(128*1024+1)}
    raise 'invalid full metadata size' unless raw && raw.bytesize<=128*1024 && raw.end_with?("\n")
    raise 'full metadata digest mismatch' unless windows_sha256(raw,windows_functions)==digest
    header=raw.split("\n",2)[0].split("\t")
    raise 'full metadata profile mismatch' unless header.size==11 && header[0,6]==['BS2CHECKPOINT2',gen]+binding
  end
  MAX_BYTES=16*1024*1024
  @written={}
  def self.log(*v)
    File.open(File.join(ROOT,'checkpoint.log'),'ab'){|f|f.puts(v.join(' '))}
  rescue StandardError
    nil
  end
  def self.directory
    value=ENV['BS2_COOP_CHECKPOINT_DIR']
    return nil if !value || value.empty?
    path=File.expand_path(value)
    Dir.exist?(path) ? path : nil
  end
  def self.writer_idle?
    dir=directory
    return true unless dir
    p=File.join(File.dirname(ROOT),'bs2_coop_probe','checkpoint-writer.tsv')
    return false unless File.file?(p) && Time.now-File.mtime(p)<=2
    raw=File.open(p,'rb'){|f|f.read(64)}
    return false unless raw=="BS2CHECKPOINTWRITER1\tidle\n"
    return false if Dir.glob(File.join(dir,'coop-*.tsv')).any?{|meta|File.mtime(meta)>File.mtime(p)}
    true
  rescue IOError,SystemCallError
    false
  end
  def self.valid_generation?(gen)
    gen.is_a?(String) && gen=~/\Acoop-[0-9]{14}-[0-9]{8}\z/
  end
  # Default off, host-only. A new named generation is staged through the
  # normal F5 path, not through ordinary DataManager.save_game. No automatic
  # restore or file deletion. Limit auto stages to 24 per launch.
  def self.autosave_tick
    return unless ENV['BS2_COOP_AUTOSAVE']=='1' && ENV['BS2_COOP_IDLE_REPORTING']=='1'
    now=Time.now
    @autosave_due||=now+300
    return if now<@autosave_due || (@autosave_count||0)>=24
    # Limit IPC checks/retries to once every five seconds when due.
    return if @autosave_check && now-@autosave_check>=0 && now-@autosave_check<5
    @autosave_check=now
    return unless defined?(BS2CoopProbe) && BS2CoopProbe.checkpoint_idle? && writer_idle?
    p=File.join(File.dirname(ROOT),'bs2_coop_probe','checkpoint-autosave.tsv')
    age=now-File.mtime(p)
    return unless age>=0 && age<=0.9 && File.open(p,'rb'){|f|f.read(64)}=="BS2AUTOSAVE1\tready\n"
    # Stage at most once per 300 seconds, even if the server rejects.
    @autosave_due=now+300
    @autosave_count=(@autosave_count||0)+1
    gen=save
    log('AUTOSAVE_STAGED',gen) if gen
  rescue StandardError
    nil
  end
  # Only manual F5, and only a fresh local bridge witness. The server
  # rechecks every lock and the complete guest/world state before commit.
  def self.solo_save_ready?
    return false if ENV['BS2_COOP_AUTOSAVE']=='1'
    return false unless writer_idle? && defined?(BS2CoopProbe) && BS2CoopProbe.checkpoint_idle?(true)
    p=File.join(File.dirname(ROOT),'bs2_coop_probe','checkpoint-solo-ready.tsv')
    age=Time.now-File.mtime(p)
    age>=0 && age<=1.5 && File.open(p,'rb'){|f|f.read(64)}=="BS2SOLOCHECKPOINT1\tready\n"
  rescue StandardError
    false
  end
  def self.save
    return nil if (defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?) || (defined?(BS2CoopReverseHostJoin) && BS2CoopReverseHostJoin.busy?)
    return nil if defined?(BS2CoopHostDeath) && BS2CoopHostDeath.busy?
    return nil if defined?(BS2CoopSolo) && BS2CoopSolo.host_locked?
    dir=directory
    return nil if (ENV['BS2_REVERSE_JOIN_PRIVATE']=='1' || ENV['BS2_COOP_AUTOSAVE']=='1') && dir && !writer_idle?
    return nil unless dir && defined?(BS2Progress) && BS2Progress.safe_map? &&
      defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id
    binding=verified_checkpoint_binding(dir)
    if defined?(BS2CoopEventInteraction)
      d=BS2CoopEventInteraction.state
      return nil if d && d[:intent]
    end
    state=BS2Progress.read_state
    return nil unless state && state[:role]==1
    return nil unless BS2CoopGuestSlot.peer_ready? || solo_save_ready?
    bag=defined?(BS2CoopGuestInventory) ? BS2CoopGuestInventory.export : nil
    if defined?(BS2CoopGuestInventory) && !bag
      log('CHECKPOINT_WAIT_GUEST_BAG')
      return nil
    end
    character=defined?(BS2CoopGuestCharacter) ? BS2CoopGuestCharacter.export : nil
    if defined?(BS2CoopGuestCharacter) && !character
      log('CHECKPOINT_WAIT_GUEST_CHARACTER')
      return nil
    end
    id=BS2CoopGuestSlot.guest_id
    actor=$game_actors[id]
    definition=$data_actors[id]
    return nil unless actor && definition && $game_party.battle_members.include?(actor)
    gen='coop-'+Time.now.strftime('%Y%m%d%H%M%S')+'-'+format('%08d',rand(100000000))
    path=File.join(dir,gen+'.rvdata2')
    meta=File.join(dir,gen+'.tsv')
    return nil if File.exist?(path) || File.exist?(meta)
    values={}
    BS2Progress::RULES.each{|k,parts| values[k]=BS2Progress.local_value(parts)}
    return nil unless values.all?{|k,v|BS2Progress.valid_value?(BS2Progress::RULES[k],v)}
    data={:magic=>MAGIC,:guest_id=>id,:guest_definition=>definition,
      :contents=>DataManager.make_save_contents,:world=>values,:guest_bag=>bag,:guest_character=>character}
    if binding
      data[:magic]=FULL_MAGIC
      data[:build_binding]=binding
    end
    tmp=path+'.tmp'
    File.open(tmp,'wb') do |f|
      f.write(full_engine_header(binding)) if binding
      Marshal.dump(data,f)
      f.flush
      f.fsync if f.respond_to?(:fsync)
    end
    raise 'checkpoint size invalid' unless File.size(tmp)>0 && File.size(tmp)<=MAX_BYTES
    File.rename(tmp,path)
    # Metadata is published last; the bridge commits only complete generations.
    File.open(meta+'.tmp','wb') do |f|
      header=binding ? ['BS2CHECKPOINT2',gen]+binding : ['BS2CHECKPOINT1',gen]
      f.puts((header+[$game_map.map_id,$game_player.x,$game_player.y,id,state[:revision]]).join("\t"))
      values.keys.sort.each{|k|v=values[k];f.puts([v.is_a?(Integer) ? 'V' : 'F',k,v.is_a?(Integer) ? v : (v ? 1 : 0)].join("\t"))}
      if bag
        f.puts(['G',bag[:gold]].join("\t"))
        [:item,:weapon,:armor].each do |kind|
          bag[kind].keys.sort.each{|id|n=bag[kind][id];f.puts(['B',kind,id,n].join("\t")) if n>0}
        end
      end
      if character
        f.puts((['P']+[:template,:class_id,:level,:exp,:hp,:mp,:tp].map{|k|character[k]}).join("\t"))
        character[:equips].each{|slot,kind,id|f.puts(['E',slot,kind,id].join("\t"))}
      end
      f.flush
      f.fsync if f.respond_to?(:fsync)
    end
    File.rename(meta+'.tmp',meta)
    @written[gen]=true
    log('CHECKPOINT_STAGED',gen,id,actor.hp,actor.mp,actor.tp)
    gen
  rescue StandardError=>e
    log('CHECKPOINT_SAVE_ERROR',e.class,e.message)
    nil
  end
  def self.resume_loaded?; !!@resume_loaded; end
  def self.windows_functions
    raise 'Win32API unavailable' unless defined?(Win32API)
    # Use the Windows system directory rather than the game's DLL search path.
    system_dir=Win32API.new('kernel32','GetSystemDirectoryA','pl','l')
    out="\0"*32768;n=system_dir.call(out,out.bytesize)
    raise 'cannot locate Windows system directory' unless n>0 && n<out.bytesize
    dll=File.join(out[0,n],'advapi32.dll')
    raise 'system crypto library unavailable' unless File.file?(dll)
    {
      :acquire=>Win32API.new(dll,'CryptAcquireContextA','pllll','i'),
      :create=>Win32API.new(dll,'CryptCreateHash','llllp','i'),
      :data=>Win32API.new(dll,'CryptHashData','lpll','i'),
      :result=>Win32API.new(dll,'CryptGetHashParam','llppl','i'),
      :destroy=>Win32API.new(dll,'CryptDestroyHash','l','i'),
      :release=>Win32API.new(dll,'CryptReleaseContext','ll','i')
    }
  end
  def self.windows_sha256(bytes,api)
    provider=0;hash=0
    provbuf=[0].pack('V');hashbuf=[0].pack('V')
    # PROV_RSA_AES=24, CRYPT_VERIFYCONTEXT|CRYPT_SILENT=0xF0000040,
    # signed 32-bit bit pattern. No persisted provider key container.
    raise 'CryptAcquireContextA failed' if api[:acquire].call(provbuf,0,0,24,-268435392)==0
    provider=provbuf.unpack('l')[0]
    raise 'invalid provider handle' if provider==0
    # CALG_SHA_256=0x800c.
    raise 'CryptCreateHash failed' if api[:create].call(provider,0x800c,0,0,hashbuf)==0
    hash=hashbuf.unpack('l')[0]
    raise 'invalid hash handle' if hash==0
    raise 'CryptHashData failed' if !bytes.empty? && api[:data].call(hash,bytes,bytes.bytesize,0)==0
    result="\0"*32;size=[32].pack('V')
    # HP_HASHVAL=2, exactly 32 output bytes.
    raise 'CryptGetHashParam failed' if api[:result].call(hash,2,result,size,0)==0
    raise 'wrong SHA256 result size' unless size.unpack('V')[0]==32
    result.unpack('H*')[0]
  ensure
    api[:destroy].call(hash) if api && hash && hash!=0
    api[:release].call(provider,0) if api && provider && provider!=0
  end
  def self.pin_reject(reason)
    log('CHECKPOINT_PIN_REJECTED',reason)
    nil
  end
  def self.pinned_resume_bytes(path,gen)
    digest=ENV['BS2_COOP_RESUME_ENGINE_SHA256'];size_text=ENV['BS2_COOP_RESUME_ENGINE_SIZE']
    return pin_reject('missing_proof') unless ENV['BS2_COOP_RESUME_GENERATION']==gen && digest && size_text &&
      digest=~/\A[0-9a-f]{64}\z/ && size_text=~/\A[1-9][0-9]{0,8}\z/
    size=size_text.to_i
    return pin_reject('invalid_size') unless (1..MAX_BYTES).include?(size)
    info=File.lstat(path)
    return pin_reject('unsafe_file') unless info.file? && !info.symlink? && info.nlink==1
    # One bounded read. Hash the exact String later given to Marshal.load;
    # never validate a path and then reopen possibly different file bytes.
    raw=File.open(path,'rb'){|f|f.read(MAX_BYTES+1)}
    return pin_reject('size_mismatch') unless raw && raw.bytesize==size
    begin
      actual=windows_sha256(raw,windows_functions)
    rescue LoadError,StandardError
      return pin_reject('verification_unavailable')
    end
    return pin_reject('digest_mismatch') unless actual==digest
    log('CHECKPOINT_PIN_VERIFIED',gen,size)
    raw
  rescue IOError,SystemCallError
    pin_reject('file_unavailable')
  end
  def self.restore(gen)
    dir=directory
    return false unless dir && valid_generation?(gen)
    allowed=@written[gen] || (ENV['BS2_COOP_RESUME_GENERATION']==gen && File.exist?(File.join(dir,gen+'.json')))
    return false unless allowed
    return false if ENV['BS2_REVERSE_JOIN_PRIVATE']=='1' && !File.file?(File.join(dir,gen+'.json'))
    binding=verified_checkpoint_binding(dir)
    verify_full_metadata(dir,gen,binding) if binding
    path=File.join(dir,gen+'.rvdata2')
    bytes=pinned_resume_bytes(path,gen)
    return false unless bytes
    if binding
      header=full_engine_header(binding)
      return false unless bytes[0,header.bytesize]==header
      bytes=bytes[header.bytesize..-1]
    end
    return false unless bytes && bytes.bytesize>2 && bytes[0,2]=="\x04\x08"
    # Marshal only the same verified local checkpoint bytes, never network data.
    data=Marshal.load(bytes)
    return false unless data.is_a?(Hash) && data[:magic]==(binding ? FULL_MAGIC : MAGIC) && data[:contents].is_a?(Hash)
    return false unless (binding ? data[:build_binding]==binding : !data.has_key?(:build_binding))
    id=data[:guest_id];definition=data[:guest_definition]
    return false unless id.is_a?(Integer) && id>0 && id<=999999 && definition && definition.id==id
    # Do not overwrite any original actor from the local database.
    return false if $data_actors[id] && !$data_actors[id].equal?(definition) && id!=BS2CoopGuestSlot.guest_id
    return false unless $data_classes[definition.class_id]
    values=data[:world]
    return false unless values.is_a?(Hash) && values.all?{|k,v|BS2Progress::RULES.has_key?(k) && BS2Progress.valid_value?(BS2Progress::RULES[k],v)}
    current=BS2Progress::RULES.keys.sort
    pickup_schema=current-BS2Progress::QUEST_KEYS
    legacy=pickup_schema.reject{|k|k.end_with?('.A') && BS2CoopEventInteraction::PICKUPS.has_key?(BS2Progress::RULES[k][0,2])}
    pre_bonfire53=current-BS2Progress::BONFIRE53_KEYS
    pre_bonfire37=pre_bonfire53-BS2Progress::BONFIRE37_KEYS
    pre_bonfire=pre_bonfire37-BS2Progress::BONFIRE_KEYS
    pre_choice_reward=pre_bonfire-BS2Progress::CHOICE_REWARD_KEYS
    pre_reward=pre_choice_reward-BS2Progress::STAGED_REWARD_KEYS
    pre_map101=pre_reward-BS2Progress::MAP101_QUEST_KEYS
    return false if binding && values.keys.sort!=current
    return false unless [current,pre_bonfire53,pre_bonfire37,pre_bonfire,pre_choice_reward,pre_reward,pre_map101,pre_map101-BS2Progress::STAGED_QUEST_KEYS,pickup_schema,legacy].include?(values.keys.sort)
    $data_actors[id]=definition
    DataManager.extract_save_contents(data[:contents])
    actor=$game_actors[id]
    raise 'restored guest missing' unless actor && actor.id==id && $game_party.battle_members.include?(actor)
    BS2CoopGuestSlot.instance_variable_set(:@guest_id,id)
    BS2CoopGuestSlot.instance_variable_set(:@ever_spawned,true)
    values.each{|k,v|raise 'world mismatch' unless BS2Progress.local_value(BS2Progress::RULES[k])==v}
    log('CHECKPOINT_WORLD_RULE_UPGRADE') if values.keys.sort!=current
    if data[:guest_bag]
      raise 'guest inventory restore failed' unless defined?(BS2CoopGuestInventory) && BS2CoopGuestInventory.import_checkpoint(data[:guest_bag])
    end
    if data[:guest_character]
      raise 'guest character metadata restore failed' unless defined?(BS2CoopGuestCharacter) && BS2CoopGuestCharacter.import_checkpoint(data[:guest_character])
    end
    log('CHECKPOINT_RESTORED',gen,id,actor.hp,actor.mp,actor.tp)
    true
  rescue StandardError=>e
    log('CHECKPOINT_LOAD_ERROR',e.class,e.message)
    false
  end
end
BS2CoopCheckpoint.log('HOOK installed')

if defined?(Scene_Map) && Scene_Map.method_defined?(:update)
  class Scene_Map
    alias_method :bs2_checkpoint_orig_update,:update
    def update(*args,&block)
      result=bs2_checkpoint_orig_update(*args,&block)
      if Input.trigger?(:F5)
        BS2CoopCheckpoint.save
      else
        BS2CoopCheckpoint.autosave_tick
      end
      result
    end
  end
end
if defined?(DataManager) && DataManager.respond_to?(:init)
  singleton=class << DataManager;self;end
  singleton.class_eval do
    alias_method :bs2_checkpoint_orig_init,:init
    def init(*args,&block)
      result=bs2_checkpoint_orig_init(*args,&block)
      gen=ENV['BS2_COOP_RESUME_GENERATION']
      if gen && !gen.empty?
        raise 'Не удалось проверить или загрузить кооп-сейв; обычные сохранения не затронуты / Cooperative checkpoint could not be verified or restored; ordinary saves untouched' unless BS2CoopCheckpoint.restore(gen)
        BS2CoopCheckpoint.instance_variable_set(:@resume_loaded,true)
      end
      result
    end
  end
end
if defined?(SceneManager) && SceneManager.respond_to?(:first_scene_class)
  singleton=class << SceneManager;self;end
  singleton.class_eval do
    alias_method :bs2_checkpoint_orig_first_scene,:first_scene_class
    def first_scene_class
      return Scene_Map if BS2CoopCheckpoint.resume_loaded?
      bs2_checkpoint_orig_first_scene
    end
  end
end
