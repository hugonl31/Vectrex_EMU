# dh.py IFACE A.B.C : a very small DHCP server (tests): offers A.B.C.50, name server A.B.C.1
import socket,sys
i,n=sys.argv[1:]; ip=lambda k: bytes(map(int,(n+'.'+str(k)).split('.')))
s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1); s.setsockopt(socket.SOL_SOCKET,25,i.encode()); s.bind(('',67))
while True:
    d,_=s.recvfrom(2000); o=d[240:]; t=0; h=b''
    while o and o[0]!=255:
        if o[0]==0: o=o[1:]; continue
        if o[0]==53: t=o[2]
        if o[0]==12: h=o[2:2+o[1]]
        o=o[2+o[1]:]
    if t not in (1,3): continue
    print('asked',t,h.decode(),flush=True)
    r=bytes([2])+d[1:8]+d[8:12]+b'\0'*4+ip(50)+ip(1)+b'\0'*4+d[28:236]+d[236:240]+bytes([53,1,2 if t==1 else 5,54,4])+ip(1)+bytes([51,4,0,0,14,16,1,4,255,255,255,0,3,4])+ip(1)+bytes([6,4])+ip(1)+b'\xff'
    s.sendto(r,('255.255.255.255',68))
