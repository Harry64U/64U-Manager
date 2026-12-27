# SPDX-License-Identifier: GPL-2.0-or-later
"""Commodore 1.2.1 build 302 F2 browser. See MENU-AUDIT-1.2.1.md."""
from time import monotonic, sleep
from live_fs import StorageError
from settings_catalogue import STATUS
from partition_persistence import NativeMenu, INPUT, MENU_BUTTON

U = 'U64 Specific Settings'
C = 'C64 and Cartridge Settings'
# A store can contribute items to several display pages. A missing mapping
# is never turned into a guessed sequence of key presses.
MAIN = ['DISK FILE BROWSER','COMMOSERVE FILE SEARCH','MEMORY & ROMS','TURBO BOOST','VIDEO SETUP',
        'AUDIO SETUP','JOYSTICK & CONTROLLERS','LED LIGHTING','NETWORK SERVICES & TIMEZONE',
        'WIRED NETWORK SETUP','WI-FI NETWORK SETUP','MODEMS','PRINTERS','USER INTERFACE',
        'BUILT-IN DRIVE A','BUILT-IN DRIVE B','SYSTEM INFORMATION']
MENU = {
    'Video Settings': ['Video'],
    'Audio Settings': ['Audio Mixer','Speaker Mixer','LEDs','SID Sockets','SID Addressing','UltiSID','SID Player'],
    'System Settings': ['Cartridge and ROM','Memory','Turbo','Machine Tweaks','User Interface','Power'],
    'Peripheral Settings': ['Drive A','Drive B','SoftIEC','Tape','Printer','Modem','Joystick'],
    'Network Settings': ['Ethernet','Wi-Fi','Network','Data Streams'],
}
PAGES = {page:section for section,pages in MENU.items() for page in pages}
USB = ['USB Mouse','USB Mouse HID Mode','USB Keyboard','USB Keyboard HID Mode']
ACTION = 'Visual SID Address Editor'
GROUPS = {
    'Video': ['System Mode','HDMI Scan Resolution','HDMI Scan lines','Palette Definition','Analog Video Mode','Digital Video Mode'],
    'Joystick': ['Joystick Swapper','Paddle Override','Mouse Mode','Mouse Sensitivity','Mouse Acceleration',
                 'Menu Mouse Navigation','Mouse Wheel Sensitivity','Mouse Wheel Direction',*USB],
    'Turbo': ['Turbo Control','CPU Speed','Badline Timing','SuperCPU Detect (D0BC)'],
    'Machine Tweaks': ['C64U Model','Burst Mode Patch','SpeedDOS Parallel Cable','Serial Bus Mode'],
    'Power': ['Power On After Power Loss','Wake On Wi-Fi'],
    'SID Player': ['SID Player Autoconfig','Allow Autoconfig uses UltiSid'],
}
ALIASES = {'LED Select Top':'Output 1','LED Select Bot':'Output 2','Joystick Swapper':'Joystick Input',
           'SpeedDOS Parallel Cable':'Parallel Cable to Drive A','Basic ROM':'BASIC ROM','Char ROM':'Character ROM',
           'REU Size':'Size','Map Ultimate Audio $DF20-DFFF':'Ultimate Audio'}
MEMORY = ['Kernal ROM','Basic ROM','Char ROM','Cartridge','RAM Expansion Unit','REU Size','Command Interface','Map Ultimate Audio $DF20-DFFF']
LIGHTS = {'LedStrip Mode':'Mode','LedStrip Auto SID Mode':'Music Detect','LedStrip Pattern':'Pattern',
          'Strip Intensity':'Brightness','Fixed Color':'Color','Color tint':'Tint'}
HEADINGS = {'ROM for 1541 mode':'ROMs','Extra RAM':'Advanced','Temp Auto Cleanup':'Temp Folder',
            'Ultimate Ident Service':'Services','SNTP Enable':'Time Synchronization',
            'Do RING sequence (incoming)':'Handshaking','Modem Offline Text':'Automated Responses',
            'Set Socket Opt TCP_NODELAY':'Tweaks'}
BREAKS = {'Video':['Analog Video Mode'],'Joystick':['Mouse Mode','Mouse Wheel Sensitivity','USB Mouse'],
          'Memory':['RAM Expansion Unit','Command Interface']}
# Native table order, independent of JSON object iteration or REST store order.
STORES = {
    'Audio Mixer': ('Audio Mixer', [
        'Vol Master',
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
        'Pan Tape Write',
    ]),
    'Speaker Mixer': ('Speaker Mixer', [
        'Speaker Enable',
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
    ]),
    'SID Sockets': ('SID Sockets Configuration', [
        'SID Socket 1',
        'SID Socket 2',
        'SID Detected Socket 1',
        'SID Detected Socket 2',
        'SID Socket 1 1K Ohm Resistor',
        'SID Socket 2 1K Ohm Resistor',
        'SID Socket 1 Capacitors',
        'SID Socket 2 Capacitors',
    ]),
    'UltiSID': ('UltiSID Configuration', [
        'UltiSID 1 Filter Curve',
        'UltiSID 2 Filter Curve',
        'UltiSID 1 Filter Resonance',
        'UltiSID 2 Filter Resonance',
        'UltiSID 1 Combined Waveforms',
        'UltiSID 2 Combined Waveforms',
        'UltiSID 1 Digis Level',
        'UltiSID 2 Digis Level',
    ]),
    'SID Addressing': ('SID Addressing', [
        'SID Socket 1 Address',
        'SID Socket 2 Address',
        'Ext DualSID Range Split',
        'UltiSID 1 Address',
        'UltiSID 2 Address',
        'UltiSID Range Split',
        'Paddle Override',
        'Auto Address Mirroring',
    ]),
    'Cartridge and ROM': ('C64 and Cartridge Settings', [
        'Cartridge',
        'Cartridge Preference',
        'Bus Operation Mode',
        'Bus Sharing - ROMs',
        'Bus Sharing - I/O1',
        'Bus Sharing - I/O2',
        'Bus Sharing - Interrupts',
        'Fast Reset',
        'Kernal ROM',
        'Basic ROM',
        'Char ROM',
        'RAM Expansion Unit',
        'REU Size',
        'REU Preload',
        'REU Preload Image',
        'REU Preload Offset',
        'Map Ultimate Audio $DF20-DFFF',
        'DMA Load Mimics ID:',
        'Command Interface',
    ]),
    'SoftIEC': ('SoftIEC Drive Settings', [
        'IEC Drive',
        'Soft Drive Bus ID',
        'Log Every Operation',
    ]),
    'Printer': ('Printer Settings', [
        'IEC printer',
        'Bus ID',
        'Output file',
        'Output type',
        'Ink density',
        'Page top margin (default is 5)',
        'Page height (default is 60)',
        'Emulation',
        'Commodore charset',
        'Epson charset',
        'IBM table 2',
    ]),
    'Network': ('Network Settings', [
        'Host Name',
        'Unique ID',
        'Network Password',
        'Ultimate Ident Service',
        'Ultimate DMA Service',
        'Telnet Remote Menu Service',
        'FTP File Service',
        'Web Remote Control Service',
        'Log to Syslog Server',
        'SNTP Enable',
        'TimeZone',
        'Time Server 1',
        'Time Server 2',
        'Time Server 3',
    ]),
    'Ethernet': ('Ethernet Settings', [
        'Use DHCP',
        'Static IP',
        'Static Netmask',
        'Static Gateway',
        'Static DNS',
    ]),
    'Wi-Fi': ('WiFi settings', [
        'Use DHCP',
        'Static IP',
        'Static Netmask',
        'Static Gateway',
        'Static DNS',
    ]),
    'Tape': ('Tape Settings', [
        'Tape Playback Rate',
    ]),
    'Drive A': ('Drive A Settings', [
        'Drive',
        'Drive Type',
        'Drive Bus ID',
        'ROM for 1541 mode',
        'ROM for 1571 mode',
        'ROM for 1581 mode',
        'Extra RAM',
        'Disk swap delay',
        'Resets when C64 resets',
        'Freezes in menu',
        'GCR Save Align Tracks',
        'Leave Menu on Mount',
        'D64 Geos Copy Protection',
        'Track Twist',
    ]),
    'Drive B': ('Drive B Settings', [
        'Drive',
        'Drive Type',
        'Drive Bus ID',
        'ROM for 1541 mode',
        'ROM for 1571 mode',
        'ROM for 1581 mode',
        'Extra RAM',
        'Disk swap delay',
        'Resets when C64 resets',
        'Freezes in menu',
        'GCR Save Align Tracks',
        'Leave Menu on Mount',
        'D64 Geos Copy Protection',
        'Track Twist',
    ]),
    'Data Streams': ('Data Streams', [
        'Stream VIC to',
        'Stream Audio to',
        'Stream Debug to',
        'Debug Stream Mode',
    ]),
    'Modem': ('Modem Settings', [
        'Modem Interface',
        'ACIA (6551) Mapping',
        'Hardware Mode',
        'Listening Port',
        'Do RING sequence (incoming)',
        'Drop connection on DTR low',
        'RTS Handshake (Rx)',
        'CTS Behavior',
        'DCD Behavior',
        'DSR Behavior',
        'Automatic Rx Pushback',
        'Modem Offline Text',
        'Modem Connect Text',
        'Modem Busy Text',
        'Set Socket Opt TCP_NODELAY',
        'Loop Delay',
    ]),
    'User Interface': ('User Interface Settings', [
        'Interface Type',
        'Navigation Style',
        'Color Scheme',
        'Auto Save Config',
        'Ulticopy Uses disk name',
        'Filename overflow squeeze',
        'Temp Auto Cleanup',
        'Temp Subfolders',
    ]),
}


def layout():
    for page in PAGES:
        if page in STORES:
            store, keys = STORES[page]
            heading = ''
            for key in keys:
                heading = HEADINGS.get(key, heading)
                yield page, heading, store, key, ALIASES.get(key,key) if store==C else key
            if page == 'SID Addressing':
                yield page, '', store, ACTION, ACTION
        elif page == 'LEDs':
            for key in ('LED Select Top','LED Select Bot'):
                yield page, 'Power LED', U, key, ALIASES[key]
            for store,heading in [('LED Strip Settings','Case Lights'),('Keyboard Lighting','Keyboard Lights')]:
                for key,label in LIGHTS.items():
                    yield page, heading, store, key, label
        elif page == 'Memory':
            for key in MEMORY:
                yield page, '', C, key, ALIASES.get(key,key)
            for drive in ('Drive A','Drive B'):
                store,keys = STORES[drive]
                for key in keys:
                    if key.startswith('ROM for '):
                        yield page, drive, store, key, key
        else:
            for key in GROUPS[page]:
                yield page, '', 'SID Addressing' if key=='Paddle Override' else U, key, ALIASES.get(key,key)


def hierarchy(rows, matched=True):
    lookup = {(r[0],r[1]):r for r in rows}
    result, placed = [], set()
    keyboard_lights = any(c=='Keyboard Lighting' and k for c,k in lookup)
    if matched:
        for page,heading,store,key,label in layout():
            if page == 'LEDs':
                if keyboard_lights and heading == 'Power LED':
                    heading = 'Power LED (if installed)'
                if not keyboard_lights and heading == 'Case Lights':
                    heading = 'LED Strip (if installed)'
            row = lookup.get((store,key))
            if not row:
                action = key == ACTION and any(c==store and k for c,k in lookup)
                row = [store,key,'—',None,dict(menuOnly=True,access='device' if action else 'unavailable')]
            meta = dict(row[4],section=PAGES[page],page=page,heading=heading,label=label,
                        divider=key in BREAKS.get(page,()),mapped=True,profile='1.2.1')
            # REST write permissions alone cannot tell us whether a firmware
            # menu entry is a status report or a locally configurable option.
            if (store,key) in STATUS or (store==U and key in USB):
                meta['information'] = True
            if page=='Joystick' and key==USB[-1]:
                meta['notes'] = ['Note: When WASD Joystick emulation is enabled, hold [CTRL] to type the W, A, S, D and RETURN characters.']
            if page=='Power' and key=='Wake On Wi-Fi':
                meta['notes'] = ["'Last State' powers the machine up if it was on when the power was lost.",
                                 "'Wake On Wi-Fi' switches it on when a magic packet arrives. Only Wi-Fi can: the wired jack is off with the machine."]
            result.append(row[:4]+[meta])
            placed.add((store,key))
    for row in rows:
        store,key = row[:2]
        if (store,key) in placed:
            continue
        meta = dict(row[4],section='Reported settings without a verified menu path',page=store,
                    label=key,mapped=False,profile='1.2.1' if matched else 'unknown')
        if meta['access']=='device':
            meta['access']='unavailable'
        result.append(row[:4]+[meta])
    return result


def navigate(request, rows, args):
    """Open only a recognized configuration page. Never select a value."""
    page, target = args.get('page'), args.get('label','')
    keys = [r[4]['label'] for r in rows if r[4]['page']==page and r[4]['mapped']]
    if not isinstance(page,str) or not isinstance(target,str):
        raise StorageError('Choose a menu page and setting.')
    special = {'Main Menu':None,'Disk File Browser':None, 'Advanced Settings':None,
               'System Information':(['left_shift','f3'],'SYSTEM INFORMATION'),
               'CommoServe File Search':(['left_shift','f5'],'COMMOSERVE FILE SEARCH')}
    if not any(r[4].get('mapped') for r in rows):
        raise StorageError('Unverified firmware menu.')
    if page=='Advanced Settings' and target not in PAGES:
        raise StorageError('Select a configuration page first.')
    if page=='Main Menu' and target not in MAIN:
        raise StorageError('Choose an item on the main menu.')
    if page in special and page not in ('Advanced Settings','Main Menu') and target:
        raise StorageError('This contextual action requires the C64U.')
    if page not in special and (page not in PAGES or not keys or (target and keys.count(target)!=1)):
        raise StorageError('This page or setting cannot be identified uniquely. Follow the displayed path.')
    # MenuScreen.text deliberately strips reverse video. Capture it here
    # without changing the screen parser used for partition persistence.
    class ExplorerScreen(NativeMenu):
        def screen(self):
            from partition_persistence import MENU_SCREEN, MenuScreen
            data = request('GET',MENU_SCREEN,'menu screen',raw=True,allow_missing=True)
            if data is None:
                return None
            frame=MenuScreen(data)
            frame.reverse=data[:1000]
            return frame
    menu = ExplorerScreen(request)
    c128=any(r[0]=='User Interface Settings' and r[1]=='Color Scheme' and r[2]=='C128 Style' for r in rows)
    stage='opening the menu'
    deadline = monotonic()+15
    def view():
        if monotonic() >= deadline:
            raise StorageError('Menu navigation timed out.')
        return menu.screen()
    def wait(predicate):
        end = monotonic()+2
        while monotonic()<end:
            screen = view()
            if screen and predicate(screen):
                return screen
            sleep(.06)
        raise StorageError('Display readback failed while '+stage+'.')
    def selected(screen, names, root):
        if not screen:
            return None
        matches = []
        for y,line in enumerate(screen.text[1:24],1):
            text = line.strip(' '+''.join(map(chr,range(32))))
            candidates=[name for name in names if text==name or (not root and text.startswith(name+' '))]
            if not candidates:
                continue
            name=max(candidates,key=len)
            start=40*y+line.index(name)
            # The C128 palette uses foreground 13 with background zero.
            # A normal background alone cannot identify its selection.
            color=screen.colors[start]
            reverse=all(c & 128 for c in screen.reverse[start:start+len(name)])
            if color >> 4 or reverse or (c128 and color==13):
                matches.append((name,y))
        return matches[0] if len(matches)==1 else None
    def root_selected(screen,names=None):
        names=names or list(PAGES)
        # A highlighted filename matching one page is insufficient evidence.
        if not screen:
            return None
        visible = [line.strip(' '+''.join(map(chr,range(32)))) for line in screen.text[1:24]]
        if len(set(visible).intersection(names)) < 2:
            return None
        return selected(screen,names,True)
    def seek(screen, names, wanted, root):
        nonlocal stage
        stage='moving to the requested row'
        seen = set()
        for _ in range(64):
            pos = root_selected(screen,names) if root else selected(screen,names,False)
            if not pos or pos in seen or names.count(pos[0])!=1:
                break
            if pos[0]==wanted:
                return screen
            seen.add(pos)
            # One arrow per verified frame. Never send RETURN, +/- or value keys.
            check = view()
            if (root_selected(check,names) if root else selected(check,names,False))!=pos:
                break
            inputs = ['cursor_up_down']
            if names.index(pos[0])>names.index(wanted):
                inputs.insert(0,'left_shift')
            tap(inputs)
            screen = wait(lambda s: selected(s,names,root) not in (None,pos))
        raise StorageError('The requested highlight could not be confirmed.')
    def tap(inputs):
        if monotonic()>=deadline or request('GET',INPUT,'keyboard status').get('keyboard',{}).get('inputs')!=[]:
            raise StorageError('Navigation stopped before a key could be sent.')
        request('POST',INPUT,'menu cursor',json_body={'events':[dict(kind='keyboard',inputs=inputs,transition='tap')]})
        sleep(.12)
    if request('GET',INPUT,'keyboard status').get('keyboard',{}).get('inputs') != []:
        raise StorageError('Release the remote keyboard before opening the menu.')
    def browser(frame):
        return bool(frame and frame.browser() and not root_selected(frame) and not root_selected(frame,MAIN))
    screen = view()
    if screen is None:
        request('PUT',MENU_BUTTON,'open menu')
        screen = wait(lambda s: browser(s) or root_selected(s,MAIN) or root_selected(s))
    if page=='Main Menu':
        screen=seek(screen,MAIN,target,True)
        if root_selected(view(),MAIN)!=root_selected(screen,MAIN):
            raise StorageError('The main menu selection changed.')
        return dict(page=page,highlight=target)
    if root_selected(screen,MAIN):
        if page=='Disk File Browser':
            screen=seek(screen,MAIN,MAIN[0],True)
            if root_selected(view(),MAIN)!=root_selected(screen,MAIN):
                raise StorageError('The main menu changed.')
            tap(['cursor_left_right'])
            screen=wait(browser)
        elif not special.get(page):
            if root_selected(view(),MAIN)!=root_selected(screen,MAIN):
                raise StorageError('The main menu changed.')
            stage='opening Advanced Settings'
            tap(['left_shift','f1'])
            screen=wait(root_selected)
    def has_title(frame, title):
        return frame is not None and any(line.strip(' '+''.join(map(chr,range(32)))).upper()==title.upper()
                   for line in frame.text[:3])
    if page=='Disk File Browser':
        if not browser(screen) or not browser(view()):
            raise StorageError('The Disk File Browser is not visible. Close other menus on the C64U.')
        return dict(page=page,highlight='')
    if special.get(page):
        inputs,title = special[page]
        if not has_title(screen,title):
            if not (browser(screen) and browser(view()) or root_selected(screen,MAIN) and root_selected(view(),MAIN)==root_selected(screen,MAIN)):
                raise StorageError('Return to the Disk File Browser first.')
            tap(inputs)
            wait(lambda frame:has_title(frame,title))
        if not has_title(view(),title):
            raise StorageError('Could not confirm the menu title.')
        return dict(page=page,highlight='')
    if browser(screen):
        if not browser(view()):
            raise StorageError('The browser changed. No keys sent.')
        stage='opening Advanced Settings'
        tap(['left_shift','f1'])
        screen = wait(root_selected)
    if root_selected(screen):
        screen = seek(screen,list(PAGES),target if page=='Advanced Settings' else page,True)
        check = view()
        if not check or root_selected(check)!=root_selected(screen):
            raise StorageError('The menu changed. Navigation stopped.')
        if page=='Advanced Settings':
            return dict(page=page,highlight=target)
        stage='opening the requested page'
        tap(['cursor_left_right'])
        screen = wait(lambda s: not root_selected(s) and selected(s,keys,False))
    elif has_title(screen,page) and selected(screen,keys,False):
        # Only reuse an open page when its identity is explicit.
        pass
    else:
        raise StorageError('Open the Disk File Browser or its F2 configuration list first. Manager will not leave an existing menu.')
    if target:
        screen = seek(screen,keys,target,False)
    check=view()
    if not check or root_selected(check) or selected(check,keys,False)!=selected(screen,keys,False):
        raise StorageError('The selected setting changed during verification.')
    return {'page':page,'highlight':target}


def matching_firmware(info):
    return (isinstance(info,dict) and info.get('product') in ('C64 Ultimate','Commodore 64 Ultimate')
            and info.get('firmware_version') == '1.2.1'
            and str(info.get('git_commit_hash','')).startswith('31687dbd'))


def open_main_menu(request):
    """Observe the firmware display. One toggle at most, never send keys."""
    from partition_persistence import MENU_SCREEN, MenuScreen

    def snapshot():
        data = request('GET', MENU_SCREEN, 'main menu display', raw=True, allow_missing=True)
        if data is None:
            return None
        screen = MenuScreen(data)
        # Match a sequence of firmware shortcuts, independent of colour,
        # cursor position, reverse video and the selected theme.
        visible = []
        for y, line in enumerate(screen.text):
            name = line.strip(' '+''.join(map(chr,range(32)))).upper()
            if name in MAIN:
                visible.append((y, MAIN.index(name)))
        if (len(visible) >= 5 and visible[0][1] == 0 and
                all(a[1] < b[1] for a,b in zip(visible, visible[1:]))):
            return tuple(visible)
        return ()

    first = snapshot()
    sleep(.12)
    second = snapshot()
    pressed = first is None and second is None
    if pressed:
        request('PUT', MENU_BUTTON, 'main menu button')
    previous = second
    end = monotonic()+4
    while monotonic() < end:
        sleep(.10)
        current = snapshot()
        if current and current == previous:
            return dict(page='Main Menu', verified=True, opened=pressed)
        previous = current
    if previous is None:
        raise StorageError('No menu display was confirmed. No second button press was sent.')
    raise StorageError('A display is active but the main menu could not be identified. No keys were sent.')
