# encoding: UTF-8
# Separate, local-only cooperative checkpoint. Never overwrite ordinary saves.
module BS2CoopCheckpoint
  ROOT=File.expand_path(File.dirname(__FILE__))
  MAGIC='BS2COOP_CHECKPOINT1'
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
  def self.save
    return nil if (defined?(BS2CoopReversePreview) && BS2CoopReversePreview.active?) || (defined?(BS2CoopReverseHostJoin) && BS2CoopReverseHostJoin.busy?)
    return nil if defined?(BS2CoopHostDeath) && BS2CoopHostDeath.busy?
    return nil if defined?(BS2CoopSolo) && BS2CoopSolo.host_locked?
    dir=directory
    return nil if ENV['BS2_REVERSE_JOIN_PRIVATE']=='1' && dir && !writer_idle?
    return nil unless dir && defined?(BS2Progress) && BS2Progress.safe_map? &&
      defined?(BS2CoopGuestSlot) && BS2CoopGuestSlot.guest_id
    if defined?(BS2CoopEventInteraction)
      d=BS2CoopEventInteraction.state
      return nil if d && d[:intent]
    end
    state=BS2Progress.read_state
    return nil unless state && state[:role]==1 && BS2CoopGuestSlot.peer_ready?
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
    tmp=path+'.tmp'
    File.open(tmp,'wb') do |f|
      Marshal.dump(data,f)
      f.flush
      f.fsync if f.respond_to?(:fsync)
    end
    raise 'checkpoint size invalid' unless File.size(tmp)>0 && File.size(tmp)<=MAX_BYTES
    File.rename(tmp,path)
    # Metadata is published last; the bridge commits only complete generations.
    File.open(meta+'.tmp','wb') do |f|
      f.puts(['BS2CHECKPOINT1',gen,$game_map.map_id,$game_player.x,$game_player.y,id,state[:revision]].join("\t"))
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
  def self.restore(gen)
    dir=directory
    return false unless dir && valid_generation?(gen)
    allowed=@written[gen] || (ENV['BS2_COOP_RESUME_GENERATION']==gen && File.exist?(File.join(dir,gen+'.json')))
    return false unless allowed
    return false if ENV['BS2_REVERSE_JOIN_PRIVATE']=='1' && !File.file?(File.join(dir,gen+'.json'))
    path=File.join(dir,gen+'.rvdata2')
    return false unless File.file?(path) && File.size(path)>0 && File.size(path)<=MAX_BYTES
    # Marshal only for our own local checkpoints, never network-provided blobs.
    data=File.open(path,'rb'){|f|Marshal.load(f)}
    return false unless data.is_a?(Hash) && data[:magic]==MAGIC && data[:contents].is_a?(Hash)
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
    pre_reward=current-BS2Progress::STAGED_REWARD_KEYS
    pre_map101=pre_reward-BS2Progress::MAP101_QUEST_KEYS
    return false unless [current,pre_reward,pre_map101,pre_map101-BS2Progress::STAGED_QUEST_KEYS,pickup_schema,legacy].include?(values.keys.sort)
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
      BS2CoopCheckpoint.save if Input.trigger?(:F5)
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
        raise 'Cooperative checkpoint could not be restored; ordinary saves untouched' unless BS2CoopCheckpoint.restore(gen)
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
