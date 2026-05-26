#!/usr/bin/env python3
import serial
import time
import os

PORT = "/dev/serial0"   # ⚠️ แก้ให้ตรงกับเครื่องคุณ
BAUD = 115200
DELAY = 0.08            # ⏱️ เพิ่มเล็กน้อยรองรับแพ็กเก็ตที่ใหญ่ขึ้น (ปรับลดได้หาก loss_rate < 2%)
CHUNK_RAW = 6           # ✅ เพิ่มจาก 6 → 7 (ลิมิต 20 Byte: P(1)+SEQ(3)+:(1)+HEX(14)+\n(1) = 20 พอดี)

def send_pkt(ser, txt):
    ser.write(txt.encode('ascii'))
    ser.flush()
    time.sleep(DELAY)

def main():
    img_path = "photo.jpg"
    if not os.path.exists(img_path):
        print("❌ ไม่พบไฟล์ photo.jpg"); return

    with open(img_path, "rb") as f:
        data = f.read()

    total_bytes = len(data)
    total_pkts = (total_bytes + CHUNK_RAW - 1) // CHUNK_RAW

    print(f"📡 เปิด LoRa @ {PORT} | CHUNK={CHUNK_RAW}B/pkt | DELAY={DELAY}s")
    print(f"📦 เตรียมส่ง: {total_pkts} ก้อน | {total_bytes} Bytes")
    print("⏱️ คาดการณ์เวลาส่งโดยประมาณ: {:.1f} นาที".format(total_pkts * DELAY / 60))

    try:
        ser = serial.Serial(PORT, baudrate=BAUD, timeout=1)
        time.sleep(0.3)
        ser.reset_input_buffer()

        # 1️⃣ START (ใช้ \n แทน \r\n เพื่อประหยัดพื้นที่)
        send_pkt(ser, f"S{total_pkts}\n")
        print("📤 START sent")

        # 2️⃣ DATA
        seq = 0
        for i in range(0, total_bytes, CHUNK_RAW):
            chunk = data[i:i+CHUNK_RAW]
            # ✅ ยาว 20 Byte พอดีเมื่อ CHUNK_RAW=7 และ seq < 1000
            pkt = f"P{seq:03d}:{chunk.hex()}\n"
            send_pkt(ser, pkt)
            seq += 1

            if seq % 100 == 0 or seq == total_pkts:
                print(f"📊 Progress: {seq}/{total_pkts} ({seq/total_pkts*100:.0f}%)")

        # 3️⃣ END
        send_pkt(ser, "E\n")
        print("📤 END sent")

        # ⚠️ รอให้คลื่น RF ส่งครบ + ระบาย Buffer
        print("⏳ รอ LoRa ระบายข้อมูลจนหมด (2 วินาที)...")
        time.sleep(2.0)
        ser.close()
        print("🏁 เสร็จสิ้น ปิดพอร์ตเรียบร้อย")

    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    main()