# encoding: UTF-8
# Host-authoritative dialogue in the same native Window_Message on the guest.
# The guest is read-only for story decisions in this initial implementation.
module BS2CoopDialogue
  ROOT=File.expand_path(File.dirname(__FILE__))
  IPC=File.join(File.dirname(ROOT),'bs2_coop_probe')
  @seq=0;@last=nil;@role=nil;@mirror_seq=nil;@pending=nil;@release=false;@cursor=nil;@last_choice=nil;@confirmed_seq=nil;@last_cursor=nil
  def self.log(*v)
    File.open(File.join(ROOT,'dialogue.log'),'ab'){|f|f.puts(v.join(' '))}
  rescue StandardError
    nil
  end
  def self.mirroring?; !!@mirror_seq; end
  def self.wait_current?; mirroring? && !@release; end
  def self.cursor; @cursor; end
  def self.confirmed_index
    @last_choice && @last_choice[0]==@mirror_seq ? @last_choice[1] : nil
  end
  def self.hex(value)
    value.to_s.encode('UTF-8').unpack('H*')[0]
  end
  def self.read_state
    p=File.join(IPC,'dialogue-in.tsv')
    return nil if Time.now-File.mtime(p)>2
    raw=File.open(p,'rb'){|f|f.read(8193)}
    return nil unless raw && raw.bytesize<=8192 && raw[-1,1]=="\n"
    rows=raw.split("\n");h=rows.shift.to_s.split("\t",-1)
    return nil unless h.length==10 && h[0]=='BS2DIALOGUE1' && h[1]=='online' &&
      ['1','2'].include?(h[2]) && h[3]=~/\A[0-9]{1,16}\z/ && h[4]=~/\A[0-9]{1,6}\z/ && ['0','1'].include?(h[5])
    state={:role=>h[2].to_i,:seq=>h[3].to_i,:map=>h[4].to_i,:active=>h[5]=='1'}
    if state[:active]
      return nil unless h[6]=~/\A[0-2]\z/ && h[7]=~/\A[0-2]\z/ && h[9]=~/\A[0-7]\z/ && h[8]=~/\A(?:[a-f0-9]{2})*\z/
      state.update(:bg=>h[6].to_i,:pos=>h[7].to_i,:face=>[h[8]].pack('H*').force_encoding('UTF-8'),:index=>h[9].to_i,:texts=>[],:choices=>[])
    end
    rows.each do |line|
      a=line.split("\t",-1)
      if a[0]=='I' && a.length==2 && a[1]=~/\A[0-7]\z/
        state[:cursor]=a[1].to_i
      elsif a[0]=='R' && a.length==3 && a[1]=~/\A[0-9]{1,16}\z/ && a[2]=~/\A[0-7]\z/
        state[:last_choice]=[a[1].to_i,a[2].to_i]
      elsif state[:active] && a.length==2 && ['T','C'].include?(a[0]) && a[1]=~/\A(?:[a-f0-9]{2})*\z/
        value=[a[1]].pack('H*').force_encoding('UTF-8')
        return nil unless value.valid_encoding?
        state[a[0]=='T' ? :texts : :choices]<<value
      else
        return nil
      end
    end
    state
  rescue IOError,SystemCallError
    nil
  end
  def self.host_report
    return unless $game_map && $game_message
    m=$game_map.map_id
    texts=$game_message.texts.map{|v|v.to_s}
    choices=$game_message.choices.map{|v|v.to_s}
    active=$game_message.busy? && (!texts.empty? || !choices.empty?)
    row=active ? [m,true,$game_message.background,$game_message.position,$game_message.face_name,$game_message.face_index,texts,choices] : [m,false]
    return if row==@last
    @last=row
    @seq+=1
    @confirmed_seq=nil;@last_cursor=nil
    lines=[]
    if active
      lines << ['BS2DIALOGUE1',@seq,m,1,row[2],row[3],hex(row[4]),row[5]].join("\t")
      texts.each{|v|lines<<['T',hex(v)].join("\t")}
      choices.each{|v|lines<<['C',hex(v)].join("\t")}
    else
      lines << ['BS2DIALOGUE1',@seq,m,0,0,0,'',0].join("\t")
    end
    raw=lines.join("\n")+"\n"
    return if raw.bytesize>8192
    File.open(File.join(IPC,'dialogue-out.tsv'),'wb'){|f|f.write(raw)}
    log('HOST_DIALOGUE',@seq,active,texts.length,choices.length)
  rescue StandardError=>e
    log('DIALOGUE_REPORT_ERROR',e.class,e.message)
  end
  def self.host_cursor(index,confirmed=false)
    return unless @role==1 && @last && @last[1] && @last[7] && !@last[7].empty? &&
      index.is_a?(Integer) && index>=0 && index<@last[7].length
    return if @confirmed_seq==@seq
    row=[@seq,index,confirmed ? 1 : 0]
    return if row==@last_cursor
    File.open(File.join(IPC,'dialogue-cursor.tsv'),'wb'){|f|f.puts(row.join("\t"))}
    @last_cursor=row
    @confirmed_seq=@seq if confirmed
    log(confirmed ? 'HOST_CHOICE_CONFIRMED' : 'HOST_CHOICE_CURSOR',@seq,index)
  rescue StandardError=>e
    log('DIALOGUE_CURSOR_ERROR',e.class,e.message)
  end
  def self.guest_poll(state)
    return unless $game_map && $game_message && defined?(BS2Progress) && BS2Progress.saving_blocked?
    @cursor=state && state[:cursor]
    @last_choice=state[:last_choice] if state && state[:last_choice]
    if state && state[:active] && state[:map]==$game_map.map_id
      if @mirror_seq!=state[:seq]
        @pending=state
        @release=true if mirroring?
      end
    else
      @pending=nil
      @release=true if mirroring?
    end
    if mirroring? && @release && !$game_message.busy?
      log('GUEST_DIALOGUE_CLOSED',@mirror_seq)
      @mirror_seq=nil
      @release=false
    end
    return if mirroring? || !@pending || $game_message.busy? || $game_map.interpreter.running?
    desired=@pending;@pending=nil
    @mirror_seq=desired[:seq];@release=false
    $game_message.face_name=desired[:face]
    $game_message.face_index=desired[:index]
    $game_message.background=desired[:bg]
    $game_message.position=desired[:pos]
    desired[:texts].each{|v|$game_message.add(v)}
    $game_message.choices.replace(desired[:choices])
    $game_message.choice_cancel_type=0
    $game_message.choice_proc=Proc.new{|n|}
    log('GUEST_DIALOGUE_OPEN',@mirror_seq,desired[:texts].length,desired[:choices].length)
  rescue StandardError=>e
    @release=true
    log('DIALOGUE_GUEST_ERROR',e.class,e.message)
  end
  def self.tick
    return if defined?(BS2CoopHostDeath) && BS2CoopHostDeath.running?
    state=read_state
    if state
      @role=state[:role]
      @role==1 ? host_report : guest_poll(state)
    elsif @role==2
      guest_poll(nil)
    end
  end
end
if defined?(Window_Message)
  class Window_Message
    if method_defined?(:input_pause) || private_method_defined?(:input_pause)
      alias_method :bs2_dialogue_orig_pause,:input_pause
      def input_pause
        return if BS2CoopDialogue.mirroring?
        bs2_dialogue_orig_pause
      end
    end
    if method_defined?(:process_input) || private_method_defined?(:process_input)
      alias_method :bs2_dialogue_orig_input,:process_input
      def process_input
        return bs2_dialogue_orig_input unless BS2CoopDialogue.mirroring?
        if $game_message.choice?
          @choice_window.start
          @choice_window.deactivate
          while BS2CoopDialogue.wait_current?
            i=BS2CoopDialogue.cursor
            @choice_window.select(i) if i && i>=0 && i<$game_message.choices.length && @choice_window.index!=i
            Fiber.yield
          end
          selected=BS2CoopDialogue.confirmed_index
          if selected && selected>=0 && selected<$game_message.choices.length
            @choice_window.select(selected)
            BS2CoopDialogue.log('GUEST_CHOICE_CONFIRMED',selected)
            8.times{Fiber.yield}
          end
          @choice_window.close
        else
          self.pause=true
          Fiber.yield while BS2CoopDialogue.wait_current?
          self.pause=false
        end
      end
    end
  end
end
if defined?(Scene_Map) && Scene_Map.method_defined?(:update)
  class Scene_Map
    alias_method :bs2_dialogue_orig_update,:update
    def update(*args,&block)
      result=bs2_dialogue_orig_update(*args,&block)
      t=(@bs2_dialogue_ticks||0)+1
      @bs2_dialogue_ticks=t
      BS2CoopDialogue.tick if t%6==1
      result
    end
  end
end
BS2CoopDialogue.log('HOOK installed')

if defined?(Window_ChoiceList)
  class Window_ChoiceList
    alias_method :bs2_dialogue_cursor_orig_update,:update
    def update(*args,&block)
      result=bs2_dialogue_cursor_orig_update(*args,&block)
      BS2CoopDialogue.host_cursor(index,false) if active
      result
    end
    alias_method :bs2_dialogue_orig_call_ok,:call_ok_handler
    def call_ok_handler(*args,&block)
      BS2CoopDialogue.host_cursor(index,true)
      bs2_dialogue_orig_call_ok(*args,&block)
    end
  end
end
