#!/usr/bin/env python3
"""Prepare strict-sized original frames used by the playable experimental mission."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from PIL import Image
from import_game import decode_spr_frame


def action_frames(raw, base):
    """Swing frames (9406: base + 8*DAT[4A] + direction*DAT[4B]) and death frames."""
    return set(range(base + 8*raw[0x4a], base + 8*raw[0x4a] + 8*raw[0x4b])) | death_frames(raw, base)


def death_frames(raw, base):
    """A4DF: base + 8*(DAT[4A]+DAT[4B]) + 4*sum(DAT[4F..52]) frames for four directions and hit kinds."""
    start = base + 8*((raw[0x4a] + raw[0x4b]) & 255)
    return set(range(start, start + 4*sum(raw[0x4f:0x53])))


def scenario_slot_color(slot):
    return bytes.fromhex(slot['raw_record_hex'])[0]


def prepare(source, output):
    tables=json.loads((output/'templates.json').read_text(encoding='utf-8'))['armies']
    scenario=json.loads((output/'scenario.json').read_text(encoding='utf-8'))
    rules=json.loads((Path(__file__).resolve().parents[1]/'data/skirmish.json').read_text(encoding='utf-8'))
    files={p.name.upper():p for p in source.iterdir() if p.is_file()}
    palette=files['COLOR1.PAL'].read_bytes();table=files['COLOR_02.TAB'].read_bytes()
    if len(palette)!=768 or len(table)!=256:raise ValueError('Invalid palette or color table')
    wanted={};hashes={name:hashlib.sha256(files[name].read_bytes()).hexdigest() for name in ['COLOR1.PAL','COLOR_02.TAB']}
    for slot in scenario['slots']:
        if slot['slot_index'] not in [rules['player_slot'],rules['enemy_slot']]:continue
        for obj in slot['objects']:
            if obj['template_name'] not in rules['units']:continue
            key=(obj['template_file'],obj['template_index'])
            entry=tables[key[0]]['templates'][key[1]];raw=bytes.fromhex(entry['raw_record_hex'])
            base=struct.unpack_from('<H',raw,0x48)[0]
            frames=wanted.setdefault(key,set())
            frames.add(struct.unpack_from('<H',bytes.fromhex(obj['raw_record_hex']),1)[0])
            frames.add(base)
            if rules['units'][obj['template_name']]['damage']:
                frames.update(range(base,base+8*raw[0x4a]))
                frames.update(action_frames(raw, base))
    # Runtime economy objects are not initially present in the player's source slot.
    # 7, 12, 15, 22, 23, 24: buildings the enemy AI orders (227C7; 7 is the bridge of order mode 10); 16, 17, 18, 21, 26: units their producers make.
    for index in [16,17,18,21,26]:
        key=('ARMY__02.DAT',index);raw=bytes.fromhex(tables[key[0]]['templates'][index]['raw_record_hex'])
        base=struct.unpack_from('<H',raw,0x48)[0]
        wanted.setdefault(key,set()).update(range(base,base+8*raw[0x4a]))
        wanted[key].update(action_frames(raw, base)); wanted[key].update(death_frames(raw, base))
    for index in [2,3,4,5,6,7,8,9,10,11,12,13,14,15,22,23,24]:
        key=('ARMY__02.DAT',index);entry=tables[key[0]]['templates'][index]
        raw=bytes.fromhex(entry['raw_record_hex']);base=struct.unpack_from('<H',raw,0x48)[0]
        wanted.setdefault(key,set()).update(range(base,base+(8*raw[0x4a] if index in [8,10,11] else raw[0x4a] if index==14 else raw[0x4a]+1)))
        if index in [2,3,4,6,9,12,13,15,22,23,24]:   # C88C: a damaged building shows the frames [4A+4B-1, 2·4A+4B-1] of its block, the destruction stages
            wanted[key].update(range(base + raw[0x4a] + raw[0x4b] - 1, base + 2*raw[0x4a] + raw[0x4b]))
        if index in [3,4,6,12,15,23]:   # C88C: the working animation of a building is [base+4A, base+4A+4B)
            wanted[key].update(range(base + raw[0x4a], base + raw[0x4a] + raw[0x4b]))
        if index == 5:   # the fence's shapes: its neighbour table (data/line_neighbors.json) names up to ten of them
            shapes = max(bytes.fromhex(json.loads((Path(__file__).resolve().parents[1]/'data/line_neighbors.json').read_text(encoding='utf-8'))['templates']['5']['pairs_hex'])[0::2]) + 1
            wanted[key].update(range(base, base + shapes*(2*raw[0x4a] + raw[0x4b])))
        if index == 7:   # the bridge's shapes (BB8B): shape · (2·DAT[4A] + DAT[4B]) frames each, six shapes in its neighbour table
            wanted[key].update(range(base, base + 6*(2*raw[0x4a] + raw[0x4b])))
        if index == 10:
            wanted[key].update(range(base + 8*raw[0x4a], base + 8*raw[0x4a] + 8*raw[0x4b]))
        if index in [8,10,11]:
            wanted[key].update(death_frames(raw, base))
    # The horde of Teymur (slot 4, ARMY__01): its soldiers (0 swordsman, 1 archer, 5 moor, 7 rider, 12 arsonist, 19 charmed) and the tent (18).
    late=[]
    for index in [0,1,5,7,12,19,18]:
        key=('ARMY__01.DAT',index);raw=bytes.fromhex(tables[key[0]]['templates'][index]['raw_record_hex']);base=struct.unpack_from('<H',raw,0x48)[0]
        if index==18:
            wanted.setdefault(key,set()).update(range(base,base+raw[0x4a]+1))
            # C88C: the destruction stages of the tent, up to base + 2·4A + 4B - 1 (8FFh..906h); laid out after all other frames, so the places of those stay
            late.append((key,set(range(base+raw[0x4a]+1,base+2*raw[0x4a]+raw[0x4b]))))
            continue
        wanted.setdefault(key,set()).update(range(base,base+8*raw[0x4a]));wanted[key].update(action_frames(raw,base))
    wanted[('ARMY__01.DAT',20)]=set(range(0x907,0x912))   # the shackled warrior of the maps 2 and 22 (WRK F64 turns these frames)
    # The pit a worker digs (ARMY__02 19, docs/worker-orders.md): 16 frames from 874h for each of the three grounds (81D9 raises DAT[48] by 0, 10h or 20h, WRK 1078).
    wanted[('ARMY__02.DAT',19)]=set(range(0x874,0x8a4))
    # The buildings of the horde (ARMY__01: the settlement of Teymur on map 3, docs/horde.md): every frame from the template's base up to the next template's base (the construction and
    # destruction stages, the working animation, the shapes of the fence, the bridge and the gate) that has the template's size, the prison (21) its 2·DAT[4A] + DAT[4B] frames.
    sized=set()
    bases=sorted({struct.unpack_from('<H',bytes.fromhex(t['raw_record_hex']),0x48)[0] for t in tables['ARMY__01.DAT']['templates']})
    for index in [2,3,4,6,8,9,10,11,13,14,21]:
        key=('ARMY__01.DAT',index);raw=bytes.fromhex(tables[key[0]]['templates'][index]['raw_record_hex']);base=struct.unpack_from('<H',raw,0x48)[0]
        end=next((b for b in bases if b>base),base+2*raw[0x4a]+raw[0x4b])
        wanted.setdefault(key,set()).update(range(base,min(end,base+2*raw[0x4a]+raw[0x4b]) if index==21 else end));sized.add(key)
    # The scenery of the first map (slots 6 and 7: jugs, chests, manuscripts, the mage): the frame each object stands on.
    for slot in scenario['slots']:
        if slot['slot_index'] not in (6,7):continue
        for obj in slot['objects']:
            if obj['template_file'] in ('ARMY__03.DAT','ARMY__00.DAT') and obj['template_index'] in (1,9,10,11,13,24,25,26,29,30,33):
                wanted.setdefault((obj['template_file'],obj['template_index']),set()).add(struct.unpack_from('<H',bytes.fromhex(obj['raw_record_hex']),1)[0])
    # The items on the ground (ARMY__00 objects that 12546 makes, ARMY__00.WRK 86..4F3, OriginalObjectScripts.Pickup): the staffs show base + (BL & 7)/2 (up to 3), the stones cycle 6 frames from the base,
    # the crystal balls 1BBh..1BFh, the disease 1C0h..1C4h, the lightnings 8 frames from the base; the manuscripts and the jug stand on their base frame.
    for index in list(range(2,23))+list(range(25,30)):
        raw=bytes.fromhex(tables['ARMY__00.DAT']['templates'][index]['raw_record_hex']);base=struct.unpack_from('<H',raw,0x48)[0]
        frames={base}|(set(range(base,base+4)) if index<=10 else set(range(base,base+6)) if index<=13 else set(range(0x1bb,0x1c0)) if index in (14,28)
                       else set(range(0x1c0,0x1c5)) if index==15 else set(range(base,base+8)) if index in (25,26,27) else set())
        wanted.setdefault(('ARMY__00.DAT',index),set()).update(frames)
    # The stone face (ARMY__03 4, WRK 2B9): it opens by the frames 140h..154h and closes from 14Bh (OriginalObjectScripts.Face); the frames are kept only when they have its size.
    wanted.setdefault(('ARMY__03.DAT',4),set()).update(range(0x140,0x155));sized.add(('ARMY__03.DAT',4))
    # The stone wall (ARMY__03 5, WRK 3F8): 15Fh + 11·k and the ten frames of its sinking (OriginalObjectScripts.Wall), from the template's base 155h.
    wanted.setdefault(('ARMY__03.DAT',5),set()).update(range(0x155,0x181));sized.add(('ARMY__03.DAT',5))
    # The living fir (ARMY__03 7, WRK 624): it sways through the frames 1ABh..1B6h (OriginalObjectScripts.Tree).
    wanted.setdefault(('ARMY__03.DAT',7),set()).update(range(0x1ab,0x1b7));sized.add(('ARMY__03.DAT',7))
    # Jugs (ARMY__03 1, 30, 33: frames 110h..11Ah, the breaking animation of WRK E4) and the chest (9: 11Ch..127h).
    for jug in (1,30,33):wanted[('ARMY__03.DAT',jug)]=wanted.get(('ARMY__03.DAT',jug),set())|set(range(0x110,0x11b))
    wanted[('ARMY__03.DAT',9)]=wanted.get(('ARMY__03.DAT',9),set())|set(range(0x11c,0x128))
    # Rufin (ARMY__03 13, a mage who fights when attacked): 8 directions of DAT[4A] frames, the swings and the death.
    for mi in (13,3):   # the mage and his phantom (ARMY__03 3): walking, swings, death and the vanishing frames
        mage=bytes.fromhex(tables['ARMY__03.DAT']['templates'][mi]['raw_record_hex']);mbase=struct.unpack_from('<H',mage,0x48)[0]
        wanted.setdefault(('ARMY__03.DAT',mi),set()).update(range(mbase,mbase+8*mage[0x4a]));wanted[('ARMY__03.DAT',mi)].update(action_frames(mage,mbase))
        mvanish=mbase+8*(mage[0x4a]+mage[0x4b])+4*sum(mage[0x4f:0x53]);wanted[('ARMY__03.DAT',mi)].update(range(mvanish,mvanish+mage[0x78]))   # FS:105 (878D): the vanishing action plays DAT[78] frames after the death block
    # The discharge of the mages (ARMY__03 effect 0, 72x72): F0h + 4 per heading, four frames each.
    wanted[('ARMY__03.EFF',0)]=set(range(0xf0,0x110))
    # ARMY__03 effect 7 (30A0), the remains of a broken jug: 32x32, frame 11Bh.
    wanted[('ARMY__03.EFF',7)]={0x11b}
    # The remains of a raven (ARMY__03 effect 0Fh, 31E7): 50x48, 29Dh + 4 per heading / 2, four stages; of a bird (ARMY__05 effect 0, 313): 32x32, D4h.. alike.
    wanted[('ARMY__03.EFF',0x0f)]=set(range(0x29d,0x2ad));wanted[('ARMY__05.EFF',0)]=set(range(0xd4,0xe4))
    # The spent arrows (ARMY__00 effects 7 and 0Fh, 7FE and AEB): 32x32, 39h..48h.
    # The corpse of the horde (ARMY__01 effect 1, 102D): 62x62, 221h + 3 per variant + stage.
    wanted[('ARMY__01.EFF',1)]=set(range(0x221,0x221+25))
    # The dragon (ARMY__03 27, OriginalObjectScripts.Dragon, 200x230): it hides on 2BDh, rises up to 2E5h, breathes 2E5h..32Ah and lies dying on 32Ah; frames of its size only.
    wanted.setdefault(('ARMY__03.DAT',27),set()).update(range(0x2bd,0x32b));sized.add(('ARMY__03.DAT',27))
    # The dragon's effects (ARMY__03 types 10h..13h, sizes from the effect table of ARMY__03.DAT): the fire 324C (32Bh..33Eh), the fall 333A (3A3h..3BCh), the fragments 336E (2ADh..2BBh; it ends on 2BCh) and the animation 33E0 (33Fh + BL, up to the fall's frames).
    for kind,frames in {0x10:range(0x32b,0x33f),0x11:range(0x3a3,0x3bd),0x12:range(0x2ad,0x2bc),0x13:range(0x33f,0x3a3)}.items():wanted[('ARMY__03.EFF',kind)]=set(frames)
    # The birds of the first map (ARMY__05 0): 8 directions of DAT[4A] frames, 32x32, and the swing and death block behind them (shown by the hovering bird).
    bird=bytes.fromhex(tables['ARMY__05.DAT']['templates'][0]['raw_record_hex']);wanted[('ARMY__05.DAT',0)]=set(range(struct.unpack_from('<H',bird,0x48)[0],struct.unpack_from('<H',bird,0x48)[0]+8*bird[0x4a]))|action_frames(bird,struct.unpack_from('<H',bird,0x48)[0])
    # The chest with the birds (ARMY__03 29, WRK 2A6B): it stands on DAT[48] (3C8h) and opens frame by frame up to DAT[48] + 0Ah (OriginalObjectScripts.Chest).
    chest=bytes.fromhex(tables['ARMY__03.DAT']['templates'][29]['raw_record_hex']);cbase=struct.unpack_from('<H',chest,0x48)[0]
    wanted.setdefault(('ARMY__03.DAT',29),set()).update(range(cbase,cbase+0x0b));sized.add(('ARMY__03.DAT',29))
    # The ravens of the campaign maps (ARMY__03 8, WRK 6BA): birds too, 8 directions of DAT[4A] frames from DAT[48] (1B7h), 50x48, and the block behind them (the hovering bird of the brain shows e.g. 23Dh).
    raven=bytes.fromhex(tables['ARMY__03.DAT']['templates'][8]['raw_record_hex']);rbase=struct.unpack_from('<H',raven,0x48)[0];wanted[('ARMY__03.DAT',8)]=set(range(rbase,rbase+8*raven[0x4a]))|action_frames(raven,rbase)
    # The pit trap (ARMY__03 12): 19 opening frames from 289h; its first frame is the closed pit.
    wanted[('ARMY__03.DAT',12)]=set(range(0x289,0x29d))
    # Effects of ARMY__00 (WRK effect types; sizes from the type table of ARMY__00.DAT, the record w,h,u32 handler,flag starts at the 2,2 / 4F3 type 0):
    # the sparks of a strike or of a chopped tree, types 4 and 5 (frames 62h..71h and 7Dh..84h of ARMY__00.SPR).
    eff=files['ARMY__00.DAT'].read_bytes();t0=eff.find(bytes([2,2])+struct.pack('<I',0x4f3))
    for kind,frames in {2:range(0x19,0x39),7:range(0x39,0x49),3:range(0x72,0x7d),4:range(0x62,0x72),5:range(0x7d,0x85),8:range(0xbb,0xbc),10:range(0xbc,0xce),11:range(0x54,0x62),12:range(0x85,0x97),13:range(0x97,0xa9),14:range(0xa9,0xbb),0x11:range(0x19,0x39),0x12:range(0x49,0x54),0x13:range(0xce,0x104),0x14:range(0x104,0x13a),0x15:range(0x13a,0x170),0x1d:range(0x226,0x236),0x1e:range(0x1c6,0x1e6),0x1f:range(0x1e6,0x206),0x20:range(0x206,0x226),0x18:range(0x18c,0x1a5),0x16:range(0x170,0x17a),9:range(0x17a,0x18c),1:range(9,0x11),0x10:range(1,9),0x17:range(0x11,0x19)}.items():wanted[('ARMY__00.EFF',kind)]=set(frames)   # 3: the blood splash (6C7, 11 frames); 9: the fragment 8DA of the explosions A6C/AB4 (planks, two sets of 9 frames from 17Ah and 183h)
    # ARMY__02 effect type 1, the corpse (161D): 62x62; after the first stage its frames are 235h + 3·variant + stage.
    wanted[('ARMY__02.EFF',1)]=set(range(0x235,0x235+25))
    # ARMY__02 effect type 1Ah, the dust of a dropped cargo (18B8): 62x62, 8 frames from 608h + 8 per colour of the creator.
    wanted[('ARMY__02.EFF',0x1a)]=set(range(0x608,0x608+64))
    # ARMY__02 effect type 7, the dust that rises at the sides of a finished gate (16DD, frame 663h): 7x70 (the table of ARMY__02.DAT).
    wanted[('ARMY__02.EFF',7)]={0x663}
    # The flags of finished buildings and their sparks (C55, docs/object-scripts.md): ARMY__02 type 1Ch (18FC, 49x49) frames 81Ah + 5·((wind+8)&0Eh) + phase 0..9,
    # type 1Dh (1989, 32x32) frames 86Ah..873h; ARMY__01 type 1Dh (1258) frames 89Bh.., type 1Eh (12E5) frames 8EBh..8F4h.
    wanted[('ARMY__02.EFF',0x1c)]=set(range(0x81a,0x81a+80));wanted[('ARMY__02.EFF',0x1d)]=set(range(0x86a,0x874))
    wanted[('ARMY__01.EFF',0x1d)]=set(range(0x89b,0x89b+80));wanted[('ARMY__01.EFF',0x1e)]=set(range(0x8eb,0x8f5))
    def effect_size(name,index):   # the effect type table of an ARMY DAT: 2 + WORD[0] + 7·type holds width, height, u32 script, mode
        dat=files[name].read_bytes();row=2+struct.unpack_from('<H',dat,0)[0]+7*index;return {'width':dat[row],'height':dat[row+1]}
    entries=[];images=[];team_pixels=[];horde_images=[];large=[]
    last=[('ARMY__01.DAT',20),('ARMY__02.DAT',19)]   # added after the atlas was laid out: at the end, in this order, so the places of the other frames stay
    for (filename,index),frames in sorted(wanted.items(),key=lambda item:(last.index(item[0])+1 if item[0] in last else 0,item[0]))+late:
        if filename=='ARMY__00.EFF':entry={'width':eff[t0+7*index],'height':eff[t0+7*index+1]};sprite_name='ARMY__00.SPR'
        elif filename in ('ARMY__01.EFF','ARMY__02.EFF'):entry=effect_size(filename.replace('.EFF','.DAT'),index);sprite_name=filename.replace('.EFF','.SPR')
        elif filename=='ARMY__03.EFF':entry=effect_size('ARMY__03.DAT',index) if index>=0x0f else {'width':{7:32}.get(index,72),'height':{7:32}.get(index,72)};sprite_name='ARMY__03.SPR'
        elif filename=='ARMY__05.EFF':entry=effect_size('ARMY__05.DAT',index);sprite_name='ARMY__05.SPR'
        else:entry=tables[filename]['templates'][index];sprite_name=filename.replace('.DAT','.SPR')
        data=files[sprite_name].read_bytes();hashes[sprite_name]=hashlib.sha256(data).hexdigest()
        for frame in sorted(frames):
            try:pixels=decode_spr_frame(data,frame)
            except ValueError:
                if (filename,index) in sized:continue   # a frame of another template beyond the template's own
                raise
            if (filename,index) in sized and len(pixels)!=entry['width']*entry['height']:continue
            if len(pixels)!=entry['width']*entry['height']:raise ValueError(f'Frame size mismatch: {filename}:{index}:{frame}')
            image=Image.new('RGBA',(entry['width'],entry['height']))
            image.putdata([tuple((c&252)|(c>>6) for c in palette[table[v]*3:table[v]*3+3])+(255,) if v>=0 else (0,0,0,0) for v in pixels])
            # The frames of ARMY__01 (the horde) and ARMY__03 (the map's objects) fill a second page: one page of 128 cells cannot hold them under the 16384 px texture limit.
            page=1 if filename in ('ARMY__01.DAT','ARMY__01.EFF','ARMY__03.DAT','ARMY__03.EFF','ARMY__05.DAT','ARMY__05.EFF') else 0;target=horde_images if page else images
            big=max(image.size)>128   # the dragon and its fire: a cell of 128 cannot hold them, they get rows of their own below the cells
            slot=len(large if big else target);(large if big else target).append(image);team_pixels.append(pixels if any(v>=240 for v in pixels) else None)
            entries.append({'template_file':filename,'template_index':index,'frame':frame,'page':page,
                            'x':slot%32*128,'y':slot//32*128,'width':image.width,'height':image.height})
            if big:entries[-1]['large']=slot
    atlas=Image.new('RGBA',(4096,((len(images)+31)//32)*128))   # 32 columns keep the height under 16384
    for entry,image in zip([e for e in entries if not e['page']],images):atlas.paste(image,(entry['x'],entry['y']))
    atlas.save(output/'battle_frames.png')
    bottom=((len(horde_images)+31)//32)*128;x=row=0;big_entries=[e for e in entries if 'large' in e]
    for entry in sorted(big_entries,key=lambda e:-e['height']):
        if x+entry['width']>4096:x=0;bottom+=row;row=0
        entry['x'],entry['y']=x,bottom;x+=entry['width'];row=max(row,entry['height'])
    page2=Image.new('RGBA',(4096,(bottom+row+127)//128*128))
    for entry in big_entries:
        assert entry['page']==1;page2.paste(large[entry.pop('large')],(entry['x'],entry['y']))
    for entry,image in zip([e for e in entries if e['page'] and max(e['width'],e['height'])<=128],horde_images):page2.paste(image,(entry['x'],entry['y']))
    page2.save(output/'battle_frames_horde.png')
    # The owner's colour: COLOR_NN.TAB, NN = byte 0 of the owner's scenario slot (LE:1 2F79..2F90), differs from COLOR_02 only
    # in the sprite indices 240..255. Frames that use them are repeated, per table, in 64x64 slots (units are at most 62x62).
    team=[(e,v) for e,v in zip(entries,team_pixels) if v and e['width']<=64 and e['height']<=64]
    for slot,(entry,_) in enumerate(team):entry['team_slot']=slot
    # Tables of the sides that play: the player, the enemy and the observed rival of map 1 (slot 1, SkirmishRules.RivalSlot), and every slot with
    # objects on the imported maps of the campaign (the atlas is shared by all maps: the rivals of maps 2, 5, 8, 22 use table 9, Eirik on map 9 table 3).
    tables_used={scenario_slot_color(s) for s in scenario['slots'] if s['slot_index'] in [rules['player_slot'],rules['enemy_slot'],1,4]}
    for other in sorted((output/'maps').glob('*/scenario.json')) if (output/'maps').is_dir() else []:
        tables_used|={scenario_slot_color(s) for s in json.loads(other.read_text(encoding='utf-8'))['slots'] if s['objects']}
    tables_used|={scenario_slot_color(s) for s in scenario['slots'] if s['objects']}
    tables_used=sorted(n for n in tables_used if f'COLOR_{n:02d}.TAB' in files)
    for number in tables_used:
        recolor=files[f'COLOR_{number:02d}.TAB'].read_bytes();hashes[f'COLOR_{number:02d}.TAB']=hashlib.sha256(recolor).hexdigest()
        sheet=Image.new('RGBA',(4096,((len(team)+63)//64)*64))
        for slot,(entry,pixels) in enumerate(team):
            image=Image.new('RGBA',(entry['width'],entry['height']))
            image.putdata([tuple((c&252)|(c>>6) for c in palette[recolor[v]*3:recolor[v]*3+3])+(255,) if v>=0 else (0,0,0,0) for v in pixels])
            sheet.paste(image,(slot%64*64,slot//64*64))
        sheet.save(output/f'battle_frames_team_{number:02d}.png')
    (output/'battle_frames.json').write_text(json.dumps({'format_version':1,'source_sha256':hashes,'team_tables':tables_used,'frames':entries},indent=2)+'\n',encoding='utf-8')
    print(f'Prepared {len(images)} frames, {len(team)} with owner colours in {len(tables_used)} tables; playback timing and anchors remain experimental.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('source',type=Path)
    parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'assets/imported')
    args=parser.parse_args();prepare(args.source,args.output)
