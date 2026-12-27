# SPDX-License-Identifier: GPL-2.0-or-later
"""Read-only menu positioning for the recorded 1.2.1 build. No general key endpoint."""
import re
from time import monotonic, sleep
from live_fs import StorageError
from settings_explorer import MAIN, MENU, PAGES, matching_firmware
from partition_persistence import INPUT, MENU_BUTTON, MENU_SCREEN, MenuScreen
from vic_stream import FRAME_HEADER

HOME = 'Main Menu'
ROOT = 'Advanced Settings'
FILES = 'Disk File Browser'
FOLDER = 'Browser folder'
AUDIO = 'Audio Setup'
INFO = 'System Information'
SEARCH = 'CommoServe File Search'
TASKS = 'Action Menu'
HELP = {'Setup Menu Help', 'Browser Help', 'CommoServe Help'}
# Verified menu labels and their order. Never derive keys from arbitrary requests.
SLOTS = ['Disk File Browser',
 'CommoServe File Search',
 'Memory',
 'Turbo',
 'Video',
 'Audio Setup',
 'Joystick',
 'LEDs',
 'Network',
 'Ethernet',
 'Wi-Fi',
 'Modem',
 'Printer',
 'User Interface',
 'Drive A',
 'Drive B',
 'System Information']
AUDIO_LABELS = ['Audio Mixer',
 'Speaker Mixer',
 'SID Sockets Configuration',
 'UltiSID Configuration',
 'SID Addressing',
 'SID Player Behavior']
AUDIO_PAGES = ['Audio Mixer', 'Speaker Mixer', 'SID Sockets', 'UltiSID', 'SID Addressing', 'SID Player']
GROUPS = {'Power & Reset': ['Reset C64',
                   'Reboot C64',
                   'Reboot (Clr Mem)',
                   'Power OFF',
                   'Power Cycle',
                   'Save C64 Memory',
                   'Save REU Memory'],
 'Built-in Drive A': ['Turn Off', 'Reset', 'Switch to 1571', 'Switch to 1581', 'Insert Blank'],
 'Built-in Drive B': ['Turn Off', 'Reset', 'Switch to 1571', 'Switch to 1581', 'Insert Blank'],
 'Software IEC': ['Turn Off', 'Reset', 'Show Partitions', 'Set Partition here', 'Save Partitions'],
 'Printer': ['Flush/Eject', 'Reset', 'Turn On'],
 'Configuration': ['Save to Flash',
                   'Save to File',
                   'Reset from Flash',
                   'Reset to Defaults',
                   'Clear Flash Config'],
 'Streams': ['VIC Stream', 'Audio Stream'],
 'Developer': ['Machine Code Monitor',
               'Clear Debug Log',
               'Save Debug Log',
               'Save EDID to file',
               'Debug Stream']}
ROWS = {'Video': ['System Mode',
           'HDMI Scan Resolution',
           'HDMI Scan lines',
           'Palette Definition',
           'Analog Video Mode',
           'Digital Video Mode'],
 'Audio Mixer': ['Vol Master',
                 'Vol UltiSid 1',
                 'Vol UltiSid 2',
                 'Vol Socket 1',
                 'Vol Socket 2',
                 'Vol Sampler L',
                 'Vol Sampler R',
                 'Vol Drive 1',
                 'Vol Drive 2',
                 'Vol Tape Read',
                 'Vol Tape Write',
                 'Pan UltiSID 1',
                 'Pan UltiSID 2',
                 'Pan Socket 1',
                 'Pan Socket 2',
                 'Pan Sampler L',
                 'Pan Sampler R',
                 'Pan Drive 1',
                 'Pan Drive 2',
                 'Pan Tape Read',
                 'Pan Tape Write'],
 'Speaker Mixer': ['Speaker Enable',
                   'Vol UltiSid 1',
                   'Vol UltiSid 2',
                   'Vol Socket 1',
                   'Vol Socket 2',
                   'Vol Sampler L',
                   'Vol Sampler R',
                   'Vol Drive 1',
                   'Vol Drive 2',
                   'Vol Tape Read',
                   'Vol Tape Write'],
 'LEDs': ['Power LED',
          'Output 1',
          'Output 2',
          'LED Strip (if installed)',
          'Mode',
          'Music Detect',
          'Pattern',
          'Brightness',
          'Color',
          'Tint'],
 'SID Sockets': ['SID Socket 1',
                 'SID Socket 2',
                 'SID Detected Socket 1',
                 'SID Detected Socket 2',
                 'SID Socket 1 1K Ohm Resistor',
                 'SID Socket 2 1K Ohm Resistor',
                 'SID Socket 1 Capacitors',
                 'SID Socket 2 Capacitors'],
 'SID Addressing': ['SID Socket 1 Address',
                    'SID Socket 2 Address',
                    'Ext DualSID Range Split',
                    'UltiSID 1 Address',
                    'UltiSID 2 Address',
                    'UltiSID Range Split',
                    'Paddle Override',
                    'Auto Address Mirroring',
                    'Visual SID Address Editor'],
 'UltiSID': ['UltiSID 1 Filter Curve',
             'UltiSID 2 Filter Curve',
             'UltiSID 1 Filter Resonance',
             'UltiSID 2 Filter Resonance',
             'UltiSID 1 Combined Waveforms',
             'UltiSID 2 Combined Waveforms',
             'UltiSID 1 Digis Level',
             'UltiSID 2 Digis Level'],
 'SID Player': ['SID Player Autoconfig', 'Allow Autoconfig uses UltiSid'],
 'Cartridge and ROM': ['Cartridge',
                       'Cartridge Preference',
                       'Bus Operation Mode',
                       'Bus Sharing - ROMs',
                       'Bus Sharing - I/O1',
                       'Bus Sharing - I/O2',
                       'Bus Sharing - Interrupts',
                       'Fast Reset',
                       'Kernal ROM',
                       'BASIC ROM',
                       'Character ROM',
                       'RAM Expansion Unit',
                       'Size',
                       'REU Preload',
                       'REU Preload Image',
                       'REU Preload Offset',
                       'Ultimate Audio',
                       'DMA Load Mimics ID:',
                       'Command Interface'],
 'Memory': ['Kernal ROM',
            'BASIC ROM',
            'Character ROM',
            'Cartridge',
            'RAM Expansion Unit',
            'Size',
            'Command Interface',
            'Ultimate Audio',
            'Drive A',
            'ROM for 1541 mode',
            'ROM for 1571 mode',
            'ROM for 1581 mode',
            'Drive B',
            'ROM for 1541 mode',
            'ROM for 1571 mode',
            'ROM for 1581 mode'],
 'Turbo': ['Turbo Control', 'CPU Speed', 'Badline Timing', 'SuperCPU Detect (D0BC)'],
 'Machine Tweaks': ['C64U Model', 'Burst Mode Patch', 'Parallel Cable to Drive A', 'Serial Bus Mode'],
 'User Interface': ['Interface Type',
                    'Navigation Style',
                    'Color Scheme',
                    'Auto Save Config',
                    'Ulticopy Uses disk name',
                    'Filename overflow squeeze',
                    'Temp Folder',
                    'Temp Auto Cleanup',
                    'Temp Subfolders'],
 'Power': ['Power On After Power Loss',
           'Wake On Wi-Fi',
           "'Last State' powers the machine up if",
           'it was on when the power was lost.',
           "'Wake On Wi-Fi' switches it on when a",
           'magic packet arrives. Only Wi-Fi can:',
           'the wired jack is off with the machine'],
 'Drive A': ['Drive',
             'Drive Type',
             'Drive Bus ID',
             'ROMs',
             'ROM for 1541 mode',
             'ROM for 1571 mode',
             'ROM for 1581 mode',
             'Advanced',
             'Extra RAM',
             'Disk swap delay',
             'Resets when C64 resets',
             'Freezes in menu',
             'GCR Save Align Tracks',
             'Leave Menu on Mount',
             'D64 Geos Copy Protection',
             'Track Twist'],
 'Drive B': ['Drive',
             'Drive Type',
             'Drive Bus ID',
             'ROMs',
             'ROM for 1541 mode',
             'ROM for 1571 mode',
             'ROM for 1581 mode',
             'Advanced',
             'Extra RAM',
             'Disk swap delay',
             'Resets when C64 resets',
             'Freezes in menu',
             'GCR Save Align Tracks',
             'Leave Menu on Mount',
             'D64 Geos Copy Protection',
             'Track Twist'],
 'SoftIEC': ['IEC Drive', 'Soft Drive Bus ID', 'Log Every Operation'],
 'Tape': ['Tape Playback Rate'],
 'Printer': ['IEC printer',
             'Bus ID',
             'Output file',
             'Output type',
             'Ink density',
             'Page top margin (default is 5)',
             'Page height (default is 60)',
             'Emulation',
             'Commodore charset',
             'Epson charset',
             'IBM table 2'],
 'Modem': ['Modem Interface',
           'ACIA (6551) Mapping',
           'Hardware Mode',
           'Listening Port',
           'Handshaking',
           'Do RING sequence (incoming)',
           'Drop connection on DTR low',
           'RTS Handshake (Rx)',
           'CTS Behavior',
           'DCD Behavior',
           'DSR Behavior',
           'Automatic Rx Pushback',
           'Automated Responses',
           'Modem Offline Text',
           'Modem Connect Text',
           'Modem Busy Text',
           'Tweaks',
           'Set Socket Opt TCP_NODELAY',
           'Loop Delay'],
 'Joystick': ['Joystick Input',
              'Paddle Override',
              'Mouse Mode',
              'Mouse Sensitivity',
              'Mouse Acceleration',
              'Menu Mouse Navigation',
              'Mouse Wheel Sensitivity',
              'Mouse Wheel Direction',
              'USB Mouse',
              'USB Mouse HID Mode',
              'USB Keyboard',
              'USB Keyboard HID Mode',
              'Note: When WASD Joystick emulation',
              'is enabled, hold [CTRL] to type the',
              'W, A, S, D and RETURN characters.'],
 'Ethernet': ['Use DHCP',
              'Static IP',
              'Static Netmask',
              'Static Gateway',
              'Static DNS',
              'Status',
              'Active IP address',
              'Interface MAC'],
 'Wi-Fi': ['Enable',
           'Disable',
           'Disconnect',
           'Connect to last AP',
           'Select AP from list',
           'Enter AP manually',
           'Forget APs',
           'Use DHCP',
           'Static IP',
           'Static Netmask',
           'Static Gateway',
           'Static DNS',
           'Status',
           'Connected to',
           'Active IP address',
           'Interface MAC'],
 'Network': ['Host Name',
             'Unique ID',
             'Network Password',
             'Services',
             'Ultimate Ident Service',
             'Ultimate DMA Service',
             'Telnet Remote Menu Service',
             'FTP File Service',
             'Web Remote Control Service',
             'Log to Syslog Server',
             'Time Synchronization',
             'SNTP Enable',
             'TimeZone',
             'Time Server 1',
             'Time Server 2',
             'Time Server 3'],
 'Data Streams': ['Stream VIC to', 'Stream Audio to', 'Stream Debug to', 'Debug Stream Mode']}

KEYS = {'up':['left_shift','cursor_up_down'], 'down':['cursor_up_down'],
        'enter':['cursor_left_right'], 'back':['left_shift','cursor_left_right'],
        'stop':['run_stop'], 'no':['n'], ROOT:['left_shift','f1'], INFO:['left_shift','f3'],
        SEARCH:['left_shift','f5'], TASKS:['f1'], 'help':['f7']}
CATEGORIES = [*GROUPS, 'Return to Main Menu']


def action_layouts(category):
    # The firmware hides the current model and replaces Insert Blank when mounted.
    if category.startswith('Built-in Drive '):
        modes = ['Switch to 1541', 'Switch to 1571', 'Switch to 1581']
        yield ['Turn On', *modes]
        for model in modes:
            other = [key for key in modes if key != model]
            for choices in (other, []):
                prefix = ['Turn Off', 'Reset', *choices]
                if model == 'Switch to 1581':
                    yield prefix
                    yield [*prefix, 'Remove Disk']
                else:
                    yield [*prefix, 'Insert Blank']
                    yield [*prefix, 'Remove Disk', 'Save as Binary', 'Save as GCR']
    else:
        yield GROUPS[category]
        if category in ('Printer', 'Software IEC'):
            yield [{'Turn On':'Turn Off','Turn Off':'Turn On'}.get(key,key) for key in GROUPS[category]]


ACTION_NAMES = {category:{name for layout in action_layouts(category) for name in layout}
                for category in GROUPS}

SETUP_LINES = [label for name, pages in MENU.items() for label in (name,*pages)]
TABS = {HOME:MAIN, ROOT:list(PAGES), AUDIO:AUDIO_LABELS, TASKS:CATEGORIES}
TRIM = ' '+''.join(map(chr,range(32)))


def video_matches(data, video):
    """Check individual 8x8 text cells and cursor colours on a complete VIC frame."""
    height, _ = FRAME_HEADER.unpack_from(video)
    if height not in (240,272) or len(video)!=10+192*height:
        return False
    pixels = memoryview(video)[10:]
    count = errors = 0
    for pos in range(120,920):
        row,col=divmod(pos,40)
        char=data[pos]&127
        if col in (0,39) or char<32 or char==127:
            continue
        base=((height-200)//2+8*row)*192+16+4*col
        color=data[1000+pos]&15
        if not color:
            continue
        ink=False
        for y in range(base,base+1536,192):
            for b in pixels[y:y+4]:
                if (b&15)==color or b>>4==color:
                    ink=True
                    break
            if ink:
                break
        count+=1
        if ink != (char!=32):
            # Reverse video and the two reverse buttons of the save prompt.
            if char==32 and data[pos]&128:
                continue
            if data[1000+pos]>>4 or char!=32:
                return False
            errors+=1
    return count>=20 and errors<=2


def aligned(lines, names):
    # Exact ordered window, including nonselectable headings and repeated ROM labels.
    for start in range(len(names)-len(lines)+1):
        if all(text==name or text.startswith(name+' ') for (_,text),name in zip(lines,names[start:])):
            return start
    return None


class SelectionUnavailable(StorageError):
    """A known menu is visible, but a particular row cannot be selected."""


class Display(MenuScreen):
    def __init__(self, data):
        super().__init__(data)
        self.data=data
        self.lines=[(y,l.strip(TRIM)) for y,l in enumerate(self.text) if 3<=y<=22 and l.strip(TRIM)]
        self.names=[l for _,l in self.lines]
        self.kind=self.identify()

    def identify(self):
        names=self.names
        if 'Save changes to Flash?' in ''.join(names) and 'Yes  No' in self.text[13] and 'Save changes to Flash?' in self.text[11]:
            return 'save'
        if names==MAIN:
            return HOME
        if names==AUDIO_LABELS:
            return AUDIO
        if len(names)>8 and all(n in SETUP_LINES for n in names) and aligned(self.lines,SETUP_LINES) is not None:
            return ROOT
        if not names:
            return None
        if names[0]=='Setup Menu Help' and any('Select / change item' in n for n in names):
            return 'Setup Menu Help'
        if names[0]=='1. Query Screen:' and any('Query Result Screen' in n for n in names):
            return 'CommoServe Help'
        if 'Action Menu' in ''.join(names) and 'Selection context menu' in ''.join(names):
            return 'Browser Help'
        if names[0]==INFO and 'Version Information:' in names:
            return INFO
        if names[0]==SEARCH and any('Submit' in n for n in names):
            return SEARCH
        # Both drive action lists have the same labels. Require an observed
        # transition from the selected group before attributing a drive.
        # Software IEC also begins with Turn Off and Reset. Match it before short floppy menus.
        for category in sorted(ACTION_NAMES,key=lambda name:name.startswith('Built-in Drive ')):
            choices=ACTION_NAMES[category]
            positions={name:self.find(name) for name in choices}
            # On 1.2.1 Debug Stream has a two-space prefix in the Developer
            # submenu. Normalize only its alignment, never the cursor position.
            if category=='Developer':
                stream=positions.get('Debug Stream')
                first=positions.get('Machine Code Monitor')
                if first and stream==(first[0]+4,first[1]+2) and self.text[stream[0]][first[1]:stream[1]]=='  ':
                    positions['Debug Stream']=(stream[0],first[1])
            for column in {pos[1] for pos in positions.values() if pos}:
                visible=sorted((pos[0],name) for name,pos in positions.items() if pos and pos[1]==column)
                items=[name for _,name in visible]
                if items in action_layouts(category) and visible[-1][0]-visible[0][0]==len(items)-1:
                    self.actions=items
                    return 'action:drives' if category.startswith('Built-in Drive ') else 'action:'+category
        if all(self.find(n) for n in CATEGORIES):
            # A narrow command window can leave every parent label visible.
            # A second border means cursor-right could activate an action.
            borders=sum('\x07\x02' in line for line in self.text[3:23])
            if borders==1:
                return TASKS
        for page,labels in ROWS.items():
            if len(names)>=min(5,len(labels)) and aligned(self.lines,labels) is not None:
                return 'drives' if page in ('Drive A','Drive B') else page
        # Only the observed empty FTP client or a local folder with a
        # recognizable browser footer can be backed out of. Never activate
        # a file or assume an overlay is part of a listing.
        if self.browser() and self.text[24].rstrip().endswith('F7=Help'):
            path = self.text[24].rstrip()[:-7].rstrip()
            empty = names == ['< No Items >']
            local = re.fullmatch(r'/(?:USB[0-9]+|SD|Temp|Flash)/(?:[^/\\?\x00-\x1f]+/)*', path, re.I)
            if (path == '/ftp/' and empty) or (local and (empty or self.plain_listing())):
                self.folder_path = path
                return FOLDER
        if self.browser() and self.text[24].split() in (['/'], ['/','F7=Help']) and any(l.startswith(('SD ','Flash ','Temp ')) for l in names):
            # Only the native root has a Remote FTP Servers row. Never treat
            # a file called FTP inside a directory as that menu entry.
            self.actions=[text.split()[0] for text in names]
            return FILES
        return None

    def visible_information(self):
        # Read only allowlisted information already visible at the verified
        # destination. Never return a general screen dump or password fields.
        names = {
            INFO: ('Date','Time','Build date','Build machine','Software version','Ultimate FPGA core','C64U FPGA version','Flash Type','Git tag','Git branch','Git date'),
            'Joystick': ('USB Mouse HID Mode','USB Keyboard HID Mode','USB Mouse','USB Keyboard'),
            'Ethernet': ('Active IP address','Interface MAC'),
            'Wi-Fi': ('Active IP address','Interface MAC','Connected to'),
        }.get(self.kind, ())
        result = {}
        for _,text in self.lines:
            for label in names:
                if text.startswith((label+' ',label+':')):
                    value=text[len(label):].lstrip(TRIM+':')
                    if value and value.isprintable():
                        result[label]=value
                    break
        return result

    def plain_listing(self):
        # A selected filename must be present and there must be no embedded
        # frame or prompt inside the file list.
        return (all(text.isprintable() and '?' not in text for _,text in self.lines)
                and sum(self.is_selected((y,self.text[y].index(text))) for y,text in self.lines)==1)

    def cursor(self):
        if self.kind==FILES:
            matches=[i for i,(y,text) in enumerate(self.lines)
                     if self.is_selected((y,self.text[y].index(text)))]
        elif self.kind in TABS or self.kind.startswith('action:'):
            names=self.actions if self.kind.startswith('action:') else TABS[self.kind]
            matches=[i for i,n in enumerate(names) if self.is_selected(self.find(n))]
        else:
            names=ROWS[self.kind]
            start=aligned(self.lines,names)
            matches=[start+i for i,(y,l) in enumerate(self.lines)
                     if self.is_selected((y,self.text[y].index(names[start+i])))]
        if len(matches)!=1:
            raise SelectionUnavailable('Selection not unique on this menu.')
        return matches[0]

    def is_selected(self, pos):
        if not pos:
            return False
        p=40*pos[0]+pos[1]
        return bool(self.colors[p]>>4 or self.data[p]&128)


class Navigator:
    def __init__(self,request,video):
        self.request=request
        self.video=video
        self.end=monotonic()+50
        self.screen=None
        self.log=[]

    def read(self):
        if monotonic()>=self.end:
            raise StorageError('Menu navigation deadline reached.')
        return self.request('GET',MENU_SCREEN,'main menu display',raw=True,allow_missing=True)

    def idle(self):
        if self.request('GET',INPUT,'menu keyboard status').get('keyboard',{}).get('inputs')!=[]:
            raise StorageError('Release remote keyboard input first.')

    def fresh(self,after):
        until=monotonic()+2
        while monotonic()<until:
            record=self.video.latest
            if record and record[0]>after and monotonic()-record[0]<.25:
                return record[1]
            sleep(.025)
        raise StorageError('No fresh video. Check the wired connection and remote video service.')

    def observe(self,previous=None):
        deadline=monotonic()+3
        while monotonic()<deadline:
            data=self.read()
            if data and data!=previous:
                s=Display(data)
                if s.kind and video_matches(data,self.fresh(monotonic())) and self.read()==data:
                    self.screen=s
                    return s.kind
            sleep(.08)
        # Unavailable actions at the end of a list can leave the cursor
        # unchanged. Only accept that case with current matching video AND
        # repeated identical firmware readback. Never retry the key.
        if (previous and self.screen.kind.startswith('action:') and self.log[-1:] in (['up'],['down'])
                and self.read()==previous and video_matches(previous,self.fresh(monotonic()))
                and self.read()==previous):
            raise SelectionUnavailable('This command cannot be selected in the current menu.')
        raise StorageError('Could not match the current menu and live video after '+(self.log[-1] if self.log else 'opening the menu')+'.')

    def tap(self,key):
        self.idle()
        d=self.screen.data
        if self.read()!=d:
            raise StorageError('Menu moved before navigation.')
        if key=='no' and self.screen.kind!='save':
            raise StorageError('No save question was expected.')
        self.request('POST',INPUT,'menu cursor',json_body={'events':[dict(kind='keyboard',inputs=KEYS[key],transition='tap')]})
        self.log.append(key)
        sleep(.16)
        return self.observe(d)

    def leave(self):
        kind=self.screen.kind
        if kind in ROWS or kind in (AUDIO,ROOT,'drives'):
            save=self.request('GET','/v1/configs/User%20Interface%20Settings/Auto%20Save%20Config','menu save policy')
            if save.get('User Interface Settings',{}).get('Auto Save Config',{}).get('current') not in ('Ask','No'):
                raise StorageError('Cannot leave setup safely with automatic saving.')
            if self.tap('back')=='save':
                self.tap('no')
        elif kind in HELP or kind in (SEARCH,INFO,TASKS) or kind.startswith('action:'):
            self.tap('stop')
        elif kind==FOLDER:
            parent=self.screen.folder_path.rstrip('/').rsplit('/',1)[0]+'/'
            if self.tap('back') != (FILES if parent=='/' else FOLDER):
                raise StorageError('The parent folder could not be verified.')
            if parent!='/' and self.screen.folder_path!=parent:
                raise StorageError('The folder path changed unexpectedly.')
        elif kind==FILES:
            self.expect(TASKS,TASKS)
            self.seek(CATEGORIES.index('Return to Main Menu'))
            self.expect('enter',HOME)
        else:
            raise StorageError('Finish the existing prompt on the C64U before continuing.')

    def expect(self,key,destination):
        result=self.tap(key)
        if ((result=='drives' and destination in ('Drive A','Drive B')) or
                (result=='action:drives' and destination in ('action:Built-in Drive A','action:Built-in Drive B'))):
            self.screen.kind=destination
        elif result!=destination:
            raise StorageError('Could not confirm '+destination+' after '+key+'.')

    def seek(self,wanted):
        kind=self.screen.kind
        for _ in range(40):
            pos=self.screen.cursor()
            if pos==wanted:
                return
            self.expect('up' if pos>wanted else 'down',kind)
            new=self.screen.cursor()
            if not min(pos,wanted)<=new<=max(pos,wanted) or new==pos:
                break
        raise SelectionUnavailable('The requested row is unavailable or cannot be highlighted.')

    def open(self):
        self.idle()
        self.fresh(monotonic())
        if self.read() is None:
            sleep(.12)
            if self.read() is None:
                self.request('PUT',MENU_BUTTON,'main menu button')
        self.observe()

    def close(self):
        # The menu button toggles. Never press it on an absent or changing screen.
        self.idle()
        if self.read() is None:
            sleep(.12)
            if self.read() is None:
                return dict(verified=True,closed=True,alreadyClosed=True)
            raise StorageError('Menu changed during the close request.')
        self.observe()
        for _ in range(8):
            if self.screen.kind in (HOME,FILES,FOLDER):
                break
            if self.screen.kind=='save':
                self.tap('no')
            else:
                self.leave()
        else:
            raise StorageError('Could not safely exit the current page.')
        self.idle()
        previous=self.screen.data
        if self.read()!=previous:
            raise StorageError('Menu moved before closing.')
        self.request('PUT',MENU_BUTTON,'main menu button')
        until=monotonic()+4
        while monotonic()<until:
            sleep(.12)
            if self.read() is None:
                frame=self.fresh(monotonic())
                if not video_matches(previous,frame) and self.read() is None:
                    return dict(verified=True,closed=True,video=True)
        raise StorageError('Menu closure was not confirmed. Check the display for a prompt.')

    def go(self,path,selection,*,allow_parent=False):
        self.open()
        # Reuse an already verified parent. Never navigate out of an unknown dialog.
        for _ in range(8):
            if self.screen.kind in path:
                break
            self.leave()
        else:
            raise StorageError('Could not return to the requested menu.')
        try:
            self.position(path,selection)
        except SelectionUnavailable:
            # No retry, Enter or Back here. Only accept a still-visible ancestor
            # of the requested route. Transport and safety failures propagate.
            if not allow_parent or self.screen.kind not in path:
                raise
            return self.confirm(self.screen.kind, fallback=True)
        return self.confirm(path[-1])

    def confirm(self,page,*,fallback=False):
        if self.screen.kind!=page or not video_matches(self.screen.data,self.fresh(monotonic())) or self.read()!=self.screen.data:
            raise StorageError('The destination changed during verification.')
        result=dict(verified=True,video=True,page=page,keys=len(self.log))
        if not fallback and isinstance(self.screen, Display):
            observed = self.screen.visible_information()
            if observed:
                result['observed'] = observed
        if fallback:
            result['fallback']=True
        return result

    def position(self,path,selection):
        start=path.index(self.screen.kind)
        for dest in path[start+1:]:
            parent=self.screen.kind
            if dest in HELP:
                self.expect('help',dest)
            elif dest in (ROOT,TASKS,INFO,SEARCH):
                self.expect(dest,dest)
            else:
                if parent==HOME:
                    self.seek(SLOTS.index(dest))
                elif parent==AUDIO:
                    self.seek(AUDIO_PAGES.index(dest))
                elif parent==ROOT:
                    self.seek(list(PAGES).index(dest))
                elif parent==TASKS:
                    self.seek(CATEGORIES.index(dest[7:]))
                else:
                    raise StorageError('No verified path from this menu.')
                self.expect('enter',dest)
        if isinstance(selection,str):
            if self.screen.kind==FILES:
                original=self.screen.names
                if selection!='FTP':
                    matches=[i for i,name in enumerate(original) if name.split()[0]==selection]
                    if len(matches)!=1:
                        raise SelectionUnavailable('The storage device is not visible at the root.')
                    self.seek(matches[0])
                    if self.screen.names!=original or self.screen.cursor()!=matches[0]:
                        raise StorageError('The storage listing changed.')
                    return
                ftp=[i for i,name in enumerate(original)
                     if name.split()==['FTP','Remote','FTP','Servers','Ready']]
                if selection!='FTP' or len(ftp)!=1:
                    raise StorageError('Remote FTP Servers is not available at the storage root.')
                self.seek(ftp[0])
                if self.screen.names!=original or self.screen.cursor()!=ftp[0]:
                    raise StorageError('Storage changed while selecting FTP.')
                return
            if selection not in self.screen.actions:
                raise SelectionUnavailable('This action is not shown in the current menu.')
            # Only up/down are allowed after the command list opens.
            self.seek(self.screen.actions.index(selection))
            if self.screen.actions[self.screen.cursor()]!=selection:
                raise StorageError('The available commands changed.')
        elif selection is not None:
            self.seek(selection)


def route(args):
    page=args.get('page')
    label=args.get('label','')
    via=args.get('via','')
    if not all(isinstance(x,str) for x in (page,label,via,args.get('help',''),args.get('heading',''))):
        raise StorageError('Invalid menu selection.')
    path=[HOME]
    if args.get('browser') or page==FILES:
        path.append(FILES)
    if page in ROWS:
        if via==AUDIO and page in AUDIO_PAGES:
            path.append(AUDIO)
        elif via!=HOME or page not in SLOTS:
            path.append(ROOT)
        path.append(page)
    elif page.startswith('action:') and page[7:] in GROUPS:
        path.extend([TASKS,page])
    elif page in (TASKS,INFO,SEARCH,ROOT,AUDIO):
        path.append(page)
    elif page not in (HOME,FILES):
        raise StorageError('Unknown menu.')
    if len(path)>1 and path[1]==FILES and (page==HOME or page==AUDIO or page in ROWS and ROOT not in path):
        raise StorageError('Unknown browser path.')
    pos=None
    if page==FILES and re.fullmatch(r'FTP|SD|Flash|Temp|USB[0-9]+',label):
        pos=label
    elif label and page.startswith('action:'):
        if label not in ACTION_NAMES[page[7:]]:
            raise SelectionUnavailable('Unknown action.')
        pos=label
    elif label:
        names=TABS.get(page,ROWS.get(page,[]))
        possible=[i for i,name in enumerate(names) if name==label]
        if page=='Memory' and args.get('heading') in ('Drive A','Drive B') and len(possible)==2:
            possible=[possible[int(args['heading']=='Drive B')]]
        if len(possible)!=1:
            raise SelectionUnavailable('Unverified or ambiguous menu item.')
        pos=possible[0]
    tip=args.get('help')
    if tip:
        if tip not in HELP or label or not (tip=='Browser Help' and page in (HOME,FILES) or
                tip=='CommoServe Help' and page==SEARCH or tip=='Setup Menu Help' and page in (*ROWS,ROOT,AUDIO)):
            raise StorageError('Unsupported Help screen.')
        path.append(tip)
    return path,pos


def navigate_video(request,stream,host,transport,args):
    closing=args=={"close":True} and args["close"] is True
    if not closing:
        allow_parent=args.get('allowParent') is True
        page_only=False
        try:
            path,pos=route(args)
        except SelectionUnavailable:
            if not allow_parent or args.get('help'):
                raise
            path,pos=route(dict(args,label=''))
            page_only=True
    info=request('GET','/v1/info','menu firmware')
    if not matching_firmware(info):
        raise StorageError('The menu requires C64U 1.2.1 build 31687dbd.')
    with stream.observe_lock(host,transport) as observer:
        navigator=Navigator(request,observer)
        if closing:
            return navigator.close()
        result=navigator.go(path,pos,allow_parent=allow_parent)
    if page_only or result.get('fallback'):
        return dict(result,fallback=True,highlight='',requestedPage=args.get('help') or args['page'])
    return dict(result,highlight=args.get('label',''))
