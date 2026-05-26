import machine
import time
import sys
import gc

# Hardware
led = machine.Pin("LED", machine.Pin.OUT)
i2c = machine.I2C(0, scl=machine.Pin(9), sda=machine.Pin(8), freq=100000)
spi = machine.SPI(0, baudrate=1000000, polarity=0, phase=0,
                  sck=machine.Pin(2), mosi=machine.Pin(3), miso=machine.Pin(4))
cs = machine.Pin(5, machine.Pin.OUT)
cs.value(1)

def init_camera():
    for _ in range(5): led.value(not led.value()); time.sleep_ms(150)
    led.value(0)
    try:
        i2c.writeto(0x30, b'\xff\x01'); time.sleep_ms(50)
        i2c.writeto(0x30, b'\x12\x80'); time.sleep_ms(100)
        regs = [(0xFF,0x01),(0x12,0x00),(0xFF,0x00),(0x2C,0x00),
                (0xFF,0x01),(0x3D,0x38),(0xFF,0x00),(0x2E,0x01),
                (0xFF,0x01),(0x11,0x03),(0xFF,0x00),(0x0C,0x00),
                (0xFF,0x01),(0x03,0x01),(0xFF,0x00),(0x15,0x00)]
        for r, v in regs:
            i2c.writeto(0x30, bytes([r, v]))
            time.sleep_ms(5)
        return True
    except:
        return False

def capture():
    # 🟢 Capture
    led.value(1)
    gc.collect()
    try:
        # Clear & Start
        cs.value(0); spi.write(b'\x84\x01'); cs.value(1)
        time.sleep_ms(50)
        cs.value(0); spi.write(b'\x84\x02'); cs.value(1)

        # Wait Done
        t0 = time.ticks_ms()
        while True:
            cs.value(0); spi.write(b'\x41')
            st = bytearray(1); spi.readinto(st); cs.value(1)
            if st[0] & 0x08: break
            if time.ticks_diff(time.ticks_ms(), t0) > 5000:
                raise Exception("Timeout")

        # Read Size
        cs.value(0)
        spi.write(b'\x42'); l1=bytearray(1); spi.readinto(l1)
        spi.write(b'\x43'); l2=bytearray(1); spi.readinto(l2)
        spi.write(b'\x44'); l3=bytearray(1); spi.readinto(l3)
        cs.value(1)
        sz = ((l3[0]&0x7F)<<16)|(l2[0]<<8)|l1[0]

        if sz == 0 or sz > 600000:
            raise Exception("Bad Size")

        sys.stdout.buffer.write(b'START\n')
        cs.value(0); spi.write(b'\x3C')
        
        rem = sz
        while rem > 0:
            c = min(rem, 64) 
            buf = bytearray(c)
            spi.readinto(buf)
            sys.stdout.buffer.write(buf)
            rem -= c
            time.sleep_ms(2)
            
        cs.value(1)
        sys.stdout.buffer.write(b'\nEND\n')
        
        # ✅ Success
        for _ in range(3): led.value(1); time.sleep_ms(100); led.value(0); time.sleep_ms(100)
        
    except Exception as e:
        # ❌ Error
        for _ in range(5): led.value(1); time.sleep_ms(300); led.value(0); time.sleep_ms(300)

# Main
if init_camera():
    print("READY")

last = time.ticks_ms()
while True:
    # 💓 Heartbeat
    now = time.ticks_ms()
    if time.ticks_diff(now, last) >= 1000:
        led.value(not led.value())
        last = now

    try:
        if sys.stdin.read(1):
            capture()
    except: pass
    time.sleep_ms(50)