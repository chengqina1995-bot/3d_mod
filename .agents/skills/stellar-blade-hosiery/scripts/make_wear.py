"""Generate the editable 6759 wear and density atlas. Requires NumPy and Pillow."""
from pathlib import Path
from math import pi
import argparse
import numpy as np
from PIL import Image


def make_mask(output):
    N=2048
    yy,xx=np.mgrid[0:N,0:N]/(N-1)
    v=1-yy; u=(xx*2)%1
    side=(xx>=.5)
    den=np.full(v.shape,.34)
    wear=np.ones(v.shape)
    for right,center,z,hw,hh,slant in [(1,.10,.614,.132,.025,.42),(1,.124,.646,.083,.009,.34),(0,.112,.488,.116,.023,-.44),(0,.106,.329,.071,.015,-.28),(1,.18,.406,.061,.014,.31),(0,.24,.586,.071,.011,-.32),(1,.058,.255,.046,.011,.43),(0,.34,.393,.037,.009,.38)]:
        du=(u-center+.5)%1-.5
        dv=v-z-slant*du*.32
        radius=np.sqrt((du/hw)**2+(dv/(hh*(1+.15*np.tanh(du/hw*3))))**2)
        radius+=.040*np.sin(du*70+right*2)+.018*np.cos(dv*114+du*168)+.009*np.sin(du*501)
        inside=np.clip((radius-.94)*15,0,1)
        # A few filaments bridge the snag, laddering tapers back into the knit.
        strand=np.maximum(0,1-np.abs(np.sin(du*55+dv*68+.2*np.sin(dv*99)))*5)*.92
        local=np.maximum(inside,strand)
        run=np.exp(-((du/hw)*3)**2-(dv/(3.3*hh))**2)*(.5+.5*np.cos(du*1560))**5
        rim=np.exp(-((radius-1.05)/.16)**2)*(.27+.14*np.cos(du*423))
        den+=((side==right)*(rim+.19*run))
        wear=np.minimum(wear,np.where(side==right,local,1))
    # Laddered runs fan from the open snags. Their thread ends wander independently.
    for right,c,z0,z1,lean in [(1,.08,.43,.67,.35),(1,.135,.55,.72,.61),(1,.094,.49,.65,-.13),(0,.12,.37,.54,-.51),(0,.158,.43,.58,.2),(0,.105,.25,.37,.46),(1,.167,.31,.45,.31),(0,.208,.54,.66,-.31),(1,.051,.21,.30,-.29)]:
        t=(v-z0)/(z1-z0)
        path=c+lean*(v-(z0+z1)*.5)+.0018*np.sin(t*22+c*7)
        end=np.clip(np.minimum(t,1-t)*11,0,1)
        for lane in (-1,0,1):
            dist=np.abs((u-path-.0078*lane+.5)%1-.5)
            width=(.0026 if lane else .0055)*(.50+.50*np.sin(np.pi*np.clip(t,0,1)))
            strip=np.clip(1-dist/np.maximum(width,.0001),0,1)*end*(side==right)
            cross=.24+.76*(.5+.5*np.cos(v*1090+lane))**4
            wear*=1-.90*strip*(1-cross*.75)
            den+=.19*strip*cross
    # Waist reinforcement, central gusset and a scalloped transition into the legs.
    hip=v>.79
    a=xx*2*pi
    border=.818+.095*abs(np.sin(a))**1.25+.007*(.5+.5*np.cos(36*a))
    panel=np.clip((v-border)*230,0,1)
    floral=.5+.5*np.cos(83*a+22*np.sin(v*99))*np.cos(175*v+2*np.cos(59*a))
    den+=hip*(panel*(.18+.20*floral)+.20*np.exp(-((v-border)/.0035)**2)+.14*(v>.978))
    gusset=(v>.726)&(v<.794)&(u>.735)
    den+=gusset*.25
    den-=.094*np.clip((.174-v)/.060,0,1)
    density=np.clip(den,0,1)
    handoff=np.clip((v-.174)/.053,0,1)
    wear*=handoff**2*(3-2*handoff)
    blue = np.clip(.5 + .175 * np.cos(2*pi*(xx*485+yy*51)), 0, 1)
    channels = np.stack([wear, density, blue], axis=2)
    Image.fromarray(np.uint8(np.clip(channels,0,1)*255+.5)).save(output)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    make_mask(args.output)
