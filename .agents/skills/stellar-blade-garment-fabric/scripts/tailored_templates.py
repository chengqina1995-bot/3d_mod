"""Editable, metre-scale A-pose shirt and lined jacket blocks for Blender.

The bodice is sewn at its side seams and shoulders. Each sleeve starts from the
actual armhole loop. The UV atlas uses one island per cut piece; ClothMM keeps
the grain and local physical scale independently of atlas packing.
"""
import math

import bpy
from mathutils import Vector

from garment_templates import PatternMesh, measure


def steps(count):
    return [i / count for i in range(count + 1)]


class CutPieces(PatternMesh):
    def patch(self, rows, role, facing, *, flip_grain=False):
        """Orient a cut panel, then use the common UV packing and seam markers."""
        if flip_grain:
            rows = rows[::-1]
        j, i = (len(rows)-2)//2, (len(rows[0])-2)//2
        a, b = rows[j][i], rows[j][i+1]
        c, d = rows[j+1][i+1], rows[j+1][i]
        # Orient the entire sheet once so the edge turning into the cuff
        # keeps consistent winding with the outside of the sleeve.
        reverse = (c-a).cross(d-b).dot(facing((a+b+c+d)*.25)) < 0
        self.panel([[point * 1000 for point in row] for row in rows],
                   role, closed=False, reverse=reverse)


class TailoredBlock:
    ARM = 0.61
    NECK = 0.25

    def __init__(self, garment, measures):
        self.jacket = garment['template'] == 'jacket'
        self.height = measures.get('height', 1700) / 1000
        self.bust = measures.get('bust', 880) / 1000
        self.waist = measures.get('waist', 680) / 1000
        self.hip = measures.get('hip', 940) / 1000
        ease = garment.get('ease_mm', 155 if self.jacket else 85) / 1000
        length = garment.get('length_mm', self.height * (397 if self.jacket else 351)) / 1000
        self.sleeve = garment.get('sleeve_length_mm', self.height * 339) / 1000
        if not .018 <= ease <= .30 or not .20 <= length <= self.height * .61:
            raise ValueError('Tailored block needs 18–300 mm ease and a torso-length hem')
        if not .20 <= self.sleeve <= self.height * .43:
            raise ValueError('Sleeve length outside range for the tailored long-sleeve block')
        self.ease = ease
        self.neck_z = self.height * .865
        self.bottom = self.neck_z - length
        # Ellipse perimeter / lateral radius at depth-to-width ratio .65.
        waist = max(self.waist + ease + .025, (self.bust+ease)*.76)
        self.radius = [(0,(self.hip+ease)/5.23),(.34,waist/5.23),
                       (self.ARM,(self.bust+ease)/5.23),(1,self.height*.110 + ease*.075)]
        self.rows = [0,.025,.13,.23,.34,.46,.54] + [
            self.ARM + (1-self.ARM)*i/12 for i in range(13)]
        roles = ['body','sleeves','collar','cuffs','placket']
        if self.jacket:
            roles += ['lapels','lining']
        self.cut = CutPieces(roles)

    def radius_at(self, v):
        for (v0, a), (v1, b) in zip(self.radius, self.radius[1:]):
            if v <= v1:
                t = (v - v0) / (v1 - v0)
                t = t*t*(3-2*t)
                return a + (b-a)*t
        return self.radius[-1][1]

    def gap(self, v):
        if not self.jacket:
            return 0.
        t = min(1.,max(0.,(v-.55)/.45))
        return .018 + .164*t*t*(3-2*t)

    def body(self, u, v, front):
        theta = u * math.pi/2
        r = self.radius_at(v)
        x = r*math.sin(theta)
        depth = .66*r * math.cos(theta)
        z = self.bottom + (self.neck_z-self.bottom)*v
        if v > self.ARM:
            t = (v-self.ARM)/(1-self.ARM)
            throat = math.sqrt(max(0., 1-(u/self.NECK)**2))
            neck_depth = .045*self.height*(1 if front else .83)*throat
            armhole = max(0, math.sin(math.pi*t)) * .044*self.height*abs(u)**4
            depth = (1-t)*depth + t*neck_depth + armhole
            shoulder_drop = .035*self.height*max(0.,(abs(u)-self.NECK)/(1-self.NECK))
            z -= t*(shoulder_drop + (.054 if front else .013)*self.height*throat)
        return Vector((x, -depth if front else depth, z))

    def torso(self):
        pieces = [(True,-1), (True,1), (False,0)]
        for front, side in pieces:
            def row(v):
                if front:
                    gap = self.gap(v)
                    # Keep the upper neckline vertices at the same cut locations
                    # as the separate collar even when the jacket opens into a V.
                    inside = [gap+(self.NECK-gap)*t for t in steps(4)]
                    outside = [self.NECK+(1-self.NECK)*t for t in steps(12)[1:]]
                    us = [side*u for u in inside+outside]
                else:
                    us = [2*t-1 for t in steps(32)]
                return [self.body(u,v,front) for u in us]
            rows = [row(v) for v in self.rows]
            direction = Vector((0,-1 if front else 1,0))
            self.cut.patch(rows, 'body', lambda p:direction)
            if self.jacket:
                # Keep the lateral armhole positions aligned: shrinking a
                # concave sleeve opening horizontally can expose the lining
                # through the shell. Move it inward mainly in depth there.
                lining = []
                for outer_row, v in zip(rows, self.rows):
                    width = 1 - .025 * max(0., 1 - v / self.ARM)
                    inset_z = .006 * max(0., 1-v/.1) - .003 * v
                    lining.append([Vector((p.x*width, p.y*.88, p.z+inset_z))
                                   for p in outer_row])
                self.cut.patch(lining, 'lining', lambda p:-direction)
                self.cut.patch([rows[0],lining[0]], 'lining', lambda p:Vector((0,0,-1)))
                if front:
                    self.cut.patch([[a[0],b[0]] for a,b in zip(rows,lining)], 'lining',
                                   lambda p:Vector((-side,0,0)))

    def sleeve_panel(self, side):
        upper = [v for v in self.rows if v >= self.ARM]
        root = ([self.body(side,v,True) for v in upper] +
                [self.body(side,v,False) for v in upper[-2:0:-1]])
        root.append(root[0])
        center = (root[0] + root[len(root)//2])*.5
        axis = Vector((side*.67,-.052,-.742)).normalized()
        radial = Vector((side*.742,0,.67)).normalized()
        toward_rear = axis.cross(radial).normalized()
        if toward_rear.y < 0:
            toward_rear.negate()
        span = (root[len(root)//2] - root[0]).length*.5
        wrist = (self.bust*.032 + self.ease*.039)
        root_radial = (root[len(root)//2] - root[0]).normalized()
        def ring(t, radius, depth, elbow=0):
            pivot = center + axis*(self.sleeve*t) + Vector((0,elbow,0))
            # Rotate the sleeve head out of the armhole progressively, leaving
            # room at the underarm before the sleeve starts angling down.
            up = root_radial.lerp(radial, min(t/.32, 1.)).normalized()
            return [pivot - up*(radius*math.cos(a*2*math.pi)) -
                    toward_rear*(depth*math.sin(a*2*math.pi)) for a in steps(len(root)-1)]
        # Use actual sleeve cuff length to measure from the underarm/shoulder midpoint.
        levels = [(0.10,span*.87,span*.81,0),(.24,span*.74,span*.70,.006),
                  (.48,span*.62,span*.57,.014),(.54,span*.63,span*.58,.016),
                  (.65,span*.57,span*.54,.012),(.90,wrist*1.12,wrist*1.04,0)]
        rows = [root] + [ring(*level) for level in levels]
        def outward(p):
            d=p-center
            return d-axis*d.dot(axis)
        self.cut.patch(rows,'sleeves',outward,flip_grain=True)
        self.cut.patch([rows[-1],ring(.905,wrist*1.16,wrist*1.08),ring(.985,wrist*1.13,wrist*1.05),
                        ring(1,wrist*1.12,wrist*1.04),ring(1,wrist*1.04,wrist*.96)],
                       'cuffs',outward,flip_grain=True)

    def collar(self):
        n = self.NECK
        g = max(.018,self.gap(1))
        outline = [(g+(n-g)*t,True) for t in steps(8)] + [
            (n*(1-2*t),False) for t in steps(16)[1:]] + [
            (-n+(n-g)*t,True) for t in steps(8)[1:]]
        base, ridge, outer = [], [], []
        for u,front in outline:
            p=self.body(u,1,front)
            z = self.height*.012
            crest = Vector((p.x*1.035, p.y*1.04, p.z+z))
            f=abs(u)/n
            side=-1 if u<0 else 1
            ou = side*(abs(u)*1.34+(.082 if front else .02)*(1-f))
            v = 1-(.138 if front else .065)*(1-f**1.8)
            edge=self.body(ou,v,front)
            edge.y += (-1 if front else 1)*.004*(1-f)
            edge.z += .0018
            base.append(p); ridge.append(crest); outer.append(edge)
        self.cut.patch([base,ridge], 'collar', lambda p:-Vector((p.x,p.y,0)).normalized())
        self.cut.patch([ridge,outer], 'collar', lambda p:Vector((p.x,p.y,.09)).normalized())

    def trims(self):
        for side in ((-1,1) if self.jacket else (1,)):
            rows=[]
            for v in self.rows:
                span=.035 if self.jacket else .050
                g=self.gap(v)
                interval=(side*g,side*(g+span)) if self.jacket else (-span,span)
                pts=[]
                for t in (0,.12,.88,1):
                    u=interval[0]+(interval[1]-interval[0])*t
                    p=self.body(u,v,True)
                    p.y -= .002+.0018*math.sin(math.pi*t)
                    pts.append(p)
                rows.append(pts)
            self.cut.patch(rows,'placket',lambda p:Vector((0,-1,0)))
            if self.jacket:
                rows=[]
                for v,w in ((.49,.010),(.55,.047),(.68,.12),(.78,.176),(.85,.198),
                            (.87,.146),(.885,.168),(.92,.144),(.948,.086)):
                    pts=[]
                    for t in (0,.16,.45,.78,1):
                        p=self.body(side*(self.gap(v)+t*w),v,True)
                        p.y -= .006 + .008*math.sin(math.pi*t)
                        p.z += .002*t
                        pts.append(p)
                    rows.append(pts)
                self.cut.patch(rows,'lapels',lambda p:Vector((0,-1,0)))


def build_tailored(recipe):
    """Return one mesh for each shirt or jacket in a mixed version-1 recipe."""
    objects = {}
    dimensions = measure(recipe)
    for garment in recipe['garments']:
        template = garment.get('template')
        if template not in ('shirt','jacket'):
            continue
        if garment['name'] in objects or bpy.data.objects.get(garment['name']) is not None:
            raise ValueError('Choose an unused garment object name: ' + garment['name'])
        block = TailoredBlock(garment,dimensions)
        block.torso()
        for side in (-1,1):
            block.sleeve_panel(side)
        block.collar()
        block.trims()
        obj=block.cut.finish(garment['name'],template)
        obj['design_ease_mm']=round(block.ease*1000,3)
        obj['design_length_mm']=round((block.neck_z-block.bottom)*1000,3)
        obj['design_sleeve_length_mm']=round(block.sleeve*1000,3)
        objects[garment['name']] = obj
    return objects
