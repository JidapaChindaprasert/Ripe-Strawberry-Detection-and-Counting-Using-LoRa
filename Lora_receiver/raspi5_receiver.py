#!/usr/bin/env python3
import serial
import time
import os
import json
from datetime import datetime

COM_PORT = "COM12"          # ⚠️ แก้ให้ตรงกับ Pico Data Channel
BAUDRATE = 115200
OUT_FILE = "reconstructed_image.jpg"
LOG_FILE = "transmission_log.json"
CHUNK_SIZE = 6
FILL_MISSING = True

print(f"🔌 กำลังเชื่อมต่อ {COM_PORT} @ {BAUDRATE}...")
try:
    ser = serial.Serial(COM_PORT, baudrate=BAUDRATE, timeout=0.2, write_timeout=0.2)
    ser.reset_input_buffer()
    ser.reset_output_buffer()
    print("✅ เชื่อมต่อสำเร็จ | รอดักข้อมูล... (กด Ctrl+C หยุด)\n")
except Exception as e:
    print(f"❌ เปิดพอร์ตไม่สำเร็จ: {e}")
    print("💡 แก้: ปิด Thonny/REPL → เลือก COM ตัวที่ 2 ของ Pico → รันใหม่")
    exit()

total_chunks = 0
total_bytes = 0
expected_seq = 0
log_gaps = []
session_start = datetime.now().isoformat()
first_packet = True

with open(OUT_FILE, "wb") as f:
    try:
        buffer = ""
        while True:
            if ser.in_waiting > 0:
                raw = ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
                buffer += raw

                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    line = line.strip('\r').strip()
                    if not line: continue

                    if first_packet:
                        print("🟢 [FIRST PACKET] ระบบเริ่มรับข้อมูลแล้ว!")
                        first_packet = False

                    if 'Receive Data(P' in line and ')' in line:
                        try:
                            inner = line.split('Receive Data(P')[1].split(')')[0]
                            seq_str, hex_data = inner.split(':', 1)
                            seq = int(seq_str)
                            hex_data = hex_data.strip()
                            if hex_data:
                                if seq > expected_seq:
                                    gap = seq - expected_seq
                                    print(f"⚠️ ขาด Seq {expected_seq}~{seq-1} ({gap} ก้อน)")
                                    log_gaps.append({"from": expected_seq, "to": seq-1, "count": gap, "time": datetime.now().isoformat()})
                                    if FILL_MISSING:
                                        f.write(b'\x00' * (CHUNK_SIZE * gap))
                                        f.flush()
                                        total_bytes += CHUNK_SIZE * gap
                                
                                raw_bytes = bytes.fromhex(hex_data)
                                f.write(raw_bytes)
                                f.flush()
                                total_chunks += 1
                                total_bytes += len(raw_bytes)
                                expected_seq = seq + 1
                        except: pass

                    elif 'Receive Data(S' in line:
                        print("\n🟢 [START] เริ่มรับภาพใหม่")
                        total_chunks = total_bytes = expected_seq = 0
                        log_gaps = []
                    elif line == 'E' or 'Receive Data(E)' in line:
                        print("\n✅ [END] จบการส่ง!")
                        break

            time.sleep(0.01)

    except KeyboardInterrupt:
        print("\n🛑 หยุดด้วยมือ")
    finally:
        print("⏳ ดูดข้อมูลค้างสุดท้าย...")
        time.sleep(0.5)
        while ser.in_waiting > 0:
            raw = ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
            buffer += raw
            while '\n' in buffer:
                line, buffer = buffer.split('\n', 1)
                line = line.strip('\r').strip()
                if 'Receive Data(P' in line:
                    try:
                        inner = line.split('Receive Data(P')[1].split(')')[0]
                        seq = int(inner.split(':')[0])
                        hex_data = inner.split(':',1)[1].strip()
                        if hex_data: f.write(bytes.fromhex(hex_data)); f.flush()
                    except: pass
        f.flush()
        size = os.path.getsize(OUT_FILE)
        loss = sum(g["count"] for g in log_gaps)
        log_data = {"start": session_start, "end": datetime.now().isoformat(), "received": total_chunks, "missing": loss, "size": size, "gaps": log_gaps}
        with open(LOG_FILE, "w", encoding="utf-8") as lf: json.dump(log_data, lf, indent=2, ensure_ascii=False)
        print(f"\n📊 สรุป: {total_chunks} แพ็กเก็ต | หาย {loss} | ขนาด {size}B")
        ser.close()
        print("✅ ปิดการเชื่อมต่อเรียบร้อย")