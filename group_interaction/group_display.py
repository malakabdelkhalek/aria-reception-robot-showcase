import pygame, cv2, numpy as np, time, math

pygame.display.init()
pygame.font.init()
font_large  = pygame.font.SysFont('dejavusans', 18, bold=True)
font_medium = pygame.font.SysFont('dejavusans', 14)
font_small  = pygame.font.SysFont('dejavusans', 12)

GREEN=(34,197,94); BLUE=(59,130,246); RED=(239,68,68); YELLOW=(250,204,21)
WHITE=(255,255,255); BLACK=(0,0,0); DARK=(15,23,42); GREY=(100,100,120); LGREY=(180,180,190)
EMOTION_COLORS={'Happy':(34,197,94),'Sad':(99,102,241),'Angry':(239,68,68),'Surprised':(168,85,247),'Fear':(249,115,22),'Neutral':(156,163,175)}
EMOTION_EMOJI={'Happy':':)','Sad':':(','Angry':'>:(','Surprised':':O','Fear':'D:','Neutral':':|'}

class GroupDisplay:
    def __init__(self, window_name="ARIA Group Interaction"):
        self.window_name=window_name; self.message=""; self.sub_message=""
        self.msg_time=0; self.msg_duration=4.0; self._pulse=0.0; self._pulse_dir=1
        self._fps_time=time.time(); self._fps_count=0; self._fps=0.0
        self.show_fps=True; self._ss_count=0; self._W=1280; self._H=720
        self._screen=pygame.display.set_mode((self._W,self._H),pygame.RESIZABLE)
        pygame.display.set_caption(window_name)

    def _to_surf(self,frame):
        f=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
        f=cv2.resize(f,(self._W,self._H))
        return pygame.surfarray.make_surface(f.swapaxes(0,1))

    def render(self,frame,faces,message="",sub_message=""):
        if frame is None: return None
        self._fps_count+=1
        now=time.time()
        if now-self._fps_time>=1.0:
            self._fps=self._fps_count/(now-self._fps_time); self._fps_time=now; self._fps_count=0
        self._pulse+=0.06*self._pulse_dir
        if self._pulse>=1.0 or self._pulse<=0.0: self._pulse_dir*=-1
        if message: self.message=message; self.sub_message=sub_message; self.msg_time=time.time()
        self._screen.blit(self._to_surf(frame),(0,0))
        fh,fw=frame.shape[:2]; sx=self._W/fw; sy=self._H/fh
        for idx,face in enumerate(sorted(faces,key=lambda f:f['location'][3])):
            self._draw_face(face,idx,len(faces),sx,sy)
        if not faces:
            s=font_large.render("Scanning for visitors...",True,GREY)
            self._screen.blit(s,((self._W-s.get_width())//2,(self._H-s.get_height())//2))
        self._draw_hud(faces); self._draw_msg()
        return frame

    def _draw_face(self,face,idx,total,sx,sy):
        t,r,b,l=face['location']
        x1=int(l*sx); y1=int(t*sy); x2=int(r*sx); y2=int(b*sy)
        if face.get('speaking'): col,th=RED,3
        elif face.get('addressed'):
            p=self._pulse; col=(int(250*p+100*(1-p)),int(204*p+50*(1-p)),20); th=3
        elif face.get('known'): col,th=GREEN,2
        else: col,th=BLUE,2
        pygame.draw.rect(self._screen,col,(x1,y1,x2-x1,y2-y1),th)
        s=16
        for (px,py),(dx,dy) in [((x1,y1),(1,1)),((x2,y1),(-1,1)),((x1,y2),(1,-1)),((x2,y2),(-1,-1))]:
            pygame.draw.line(self._screen,col,(px,py),(px+dx*s,py),th+1)
            pygame.draw.line(self._screen,col,(px,py),(px,py+dy*s),th+1)
        lbl=f"#{idx+1} {face['name']} {int(face.get('confidence',0)*100)}%" if face.get('known') and face.get('name') and face['name']!='Unknown' else f"#{idx+1} Unknown"
        lt=font_medium.render(lbl,True,BLACK)
        pygame.draw.rect(self._screen,col,(x1,max(y1-22,0),lt.get_width()+10,20))
        self._screen.blit(lt,(x1+5,max(y1-20,2)))
        if total==1: pos="center"
        elif total==2: pos="left" if idx==0 else "right"
        elif total==3: pos=["left","center","right"][min(idx,2)]
        else:
            sv=idx/max(total-1,1)
            pos="far left" if sv<0.25 else "left" if sv<0.5 else "right" if sv<0.75 else "far right"
        self._screen.blit(font_small.render(pos,True,LGREY),(x1,min(y2+4,self._H-14)))
        if face.get('emotion'):
            emo=face['emotion']; ecol=EMOTION_COLORS.get(emo,WHITE)
            et=font_small.render(f"{EMOTION_EMOJI.get(emo,'')} {emo}",True,BLACK)
            ex=x2-et.get_width()-8; ey=min(y2+4,self._H-16)
            pygame.draw.rect(self._screen,ecol,(ex-3,ey-2,et.get_width()+6,et.get_height()+4))
            self._screen.blit(et,(ex,ey))
        if face.get('speaking'):
            cx,cy=(x1+x2)//2,y1-20; r=int(8+5*self._pulse)
            pygame.draw.circle(self._screen,RED,(cx,cy),r)
            self._screen.blit(font_small.render("MIC",True,WHITE),(cx-14,cy-6))
        if face.get('addressed'):
            cx=(x1+x2)//2; cy=(y1+y2)//2
            rx=(x2-x1)//2+int(8*self._pulse); ry=(y2-y1)//2+int(8*self._pulse)
            ac=tuple(int(c*(0.4+0.4*self._pulse)) for c in YELLOW)
            pygame.draw.ellipse(self._screen,ac,(cx-rx,cy-ry,rx*2,ry*2),2)

    def _draw_hud(self,faces):
        bar=pygame.Surface((self._W,46),pygame.SRCALPHA); bar.fill((15,23,42,210))
        self._screen.blit(bar,(0,0))
        self._screen.blit(font_large.render("ARIA",True,(59,130,246)),(14,12))
        self._screen.blit(font_large.render("Group Interaction",True,WHITE),(90,12))
        known=sum(1 for f in faces if f.get('known')); unknown=len(faces)-known
        st=font_small.render(f"Faces:{len(faces)} Known:{known} Unknown:{unknown}",True,LGREY)
        self._screen.blit(st,(self._W-st.get_width()-40,16))
        pygame.draw.circle(self._screen,GREEN if faces else GREY,(self._W-14,23),7)
        if self.show_fps:
            self._screen.blit(font_small.render(f"FPS:{self._fps:.0f}",True,GREY),(14,self._H-28))
        items=[(GREEN,"Known"),(BLUE,"Unknown"),(YELLOW,"Addressed"),(RED,"Speaking")]
        lx,ly=self._W-140,self._H-82
        for c,lb in items:
            pygame.draw.rect(self._screen,c,(lx,ly,10,10))
            self._screen.blit(font_small.render(lb,True,LGREY),(lx+14,ly-1)); ly+=18
        self._screen.blit(font_small.render("Q:quit R:reset F:fps S:screenshot",True,GREY),(14,self._H-12))

    def _draw_msg(self):
        if not self.message: return
        elapsed=time.time()-self.msg_time
        if elapsed>self.msg_duration+0.5: self.message=""; return
        alpha=255 if elapsed<=self.msg_duration else max(0,int(255*(1-(elapsed-self.msg_duration)/0.5)))
        bar_h=80 if self.sub_message else 54
        bar=pygame.Surface((self._W,bar_h),pygame.SRCALPHA); bar.fill((15,23,42,int(220*alpha/255)))
        self._screen.blit(bar,(0,self._H-bar_h-44))
        ms=font_large.render(self.message,True,WHITE)
        self._screen.blit(ms,((self._W-ms.get_width())//2,self._H-bar_h-44+8))
        if self.sub_message:
            ss=font_medium.render(self.sub_message,True,LGREY)
            self._screen.blit(ss,((self._W-ss.get_width())//2,self._H-bar_h-44+34))

    def show(self,frame):
        pygame.display.flip()

    def key(self,wait_ms=1):
        pygame.time.wait(max(1,wait_ms))
        for event in pygame.event.get():
            if event.type==pygame.QUIT: return 'q'
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_q: return 'q'
                if event.key==pygame.K_r: return 'r'
                if event.key==pygame.K_f: self.show_fps=not self.show_fps; return 'f'
                if event.key==pygame.K_s: return 's'
        return ''

    def screenshot(self,frame=None):
        self._ss_count+=1; fname=f"screenshot_{self._ss_count:03d}.jpg"
        pygame.image.save(self._screen,fname); print(f"[DISPLAY] Saved: {fname}")

    def set_addressed(self,faces,target_idx):
        for i,f in enumerate(faces): f['addressed']=(i==target_idx)

    def destroy(self):
        pygame.display.quit()
