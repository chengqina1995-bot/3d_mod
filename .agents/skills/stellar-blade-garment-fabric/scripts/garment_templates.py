"""Measured garment blocks for Blender. Layout is in mm until the mesh is made.

Front is -Y, floor is Z=0. Each piece is an editable cloth surface. Cut edges are
open except the sock toes. ClothMM and FabricUV preserve fabric direction across
the packed UV0 charts. The source tessellation carries all construction details.
"""
from bisect import bisect_right
import json
from math import cos, exp, pi, sin, sqrt, tau

import bpy
from mathutils import Vector


DEFAULTS = dict(height=1700, bust=880, waist=680, hip=940, inseam=790, foot_length=245)
TEMPLATES = {
    "sport_top": ("SportTop", ("underband", "body", "binding", "straps")),
    "leggings": ("Leggings", ("body", "waistband")),
    "knee_socks": ("KneeSocks", ("body", "cuff", "toe", "heel")),
    "pleated_skirt": ("PleatedSkirt", ("body", "waistband", "hem")),
}


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def option(options, name, default, low, high):
    value = float(options.get(name, default))
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low:g} and {high:g} mm.")
    return value


def sample(table, value):
    """Linear interpolation between measured girth and height landmarks."""
    i = max(0, min(bisect_right([row[0] for row in table], value) - 1, len(table) - 2))
    a, b = table[i:i + 2]
    t = max(0.0, min(1.0, (value - a[0]) / (b[0] - a[0])))
    return tuple(lerp(x, y, t) for x, y in zip(a[1:], b[1:]))


def radii(girth, depth_ratio):
    """Semi-axes of an ellipse, with Ramanujan's perimeter approximation."""
    width = girth / (pi * (3 * (1 + depth_ratio) - sqrt((3 + depth_ratio) * (1 + 3 * depth_ratio))))
    return width, width * depth_ratio


class PatternMesh:
    def __init__(self, regions):
        self.regions = regions
        self.verts, self.faces, self.roles = [], [], []
        self.charts, self.parameters = [], []
        self.weld = {}

    def vertex(self, pt):
        key = tuple(round(float(x), 5) for x in pt)
        index = self.weld.get(key)
        if index is None:
            index = len(self.verts)
            self.verts.append(tuple(pt))
            self.weld[key] = index
        return index

    def face(self, ids, uv, role, chart, reverse=False):
        if reverse:
            ids, uv = ids[::-1], uv[::-1]
        self.faces.append(ids)
        self.roles.append(self.regions.index(role))
        self.parameters.append((chart, uv))

    def panel(self, rows, role, *, closed=True, reverse=False):
        """Make a shared-vertex panel with a seam in corner UVs at its cut edge."""
        rows = [[Vector(pt) for pt in row] for row in rows]
        count = len(rows[0])
        segments = count if closed else count - 1
        us = []
        for row in rows:
            lengths = [0.0]
            for i in range(segments):
                lengths.append(lengths[-1] + (row[(i+1) % count] - row[i]).length)
            us.append(lengths)
        vs = [0.0]
        for a, b in zip(rows, rows[1:]):
            vs.append(vs[-1] + sum((x-y).length for x, y in zip(a, b)) / count)
        chart = len(self.charts)
        self.charts.append((max(u[-1] for u in us), vs[-1]))
        ids = [[self.vertex(pt) for pt in row] for row in rows]
        for j in range(len(rows) - 1):
            for i in range(segments):
                k = (i + 1) % count
                uv = [(us[j][i], vs[j]), (us[j][i+1], vs[j]),
                      (us[j+1][i+1], vs[j+1]), (us[j+1][i], vs[j+1])]
                label = role(j, i) if callable(role) else role
                self.face([ids[j][i], ids[j][k], ids[j+1][k], ids[j+1][i]],
                          uv, label, chart, reverse)

    def toe_cap(self, ring, side):
        """Close the toe with a triangle fan, projected on the XZ cut plane."""
        pts = [Vector(p) for p in ring]
        center = sum(pts, Vector((0, 0, 0))) / len(pts)
        xmin, xmax = min(p.x for p in pts), max(p.x for p in pts)
        zmin, zmax = min(p.z for p in pts), max(p.z for p in pts)
        chart = len(self.charts)
        self.charts.append((xmax-xmin, zmax-zmin))
        for i, p in enumerate(pts):
            tri = [center, pts[(i+1) % len(pts)], p]
            self.face([self.vertex(x) for x in tri], [(x.x-xmin, x.z-zmin) for x in tri],
                      "toe", chart, side < 0)

    def pack(self):
        """Shelf pack charts at a common physical texel density, with 1% gutters."""
        pad = 0.012
        order = sorted(range(len(self.charts)), key=lambda i: -self.charts[i][1])

        def try_scale(scale):
            positions = {}
            x, y, h = pad, pad, 0.0
            for i in order:
                w, d = (size * scale for size in self.charts[i])
                if w + 2*pad > 1:
                    return None
                if x + w + pad > 1:
                    x, y, h = pad, y+h+pad, 0.0
                if y + d + pad > 1:
                    return None
                positions[i] = (x, y)
                x += w + pad
                h = max(h, d)
            return positions

        lo, hi = 0.0, 1.0 / max(max(dims) for dims in self.charts)
        for _ in range(32):
            mid = (lo + hi) / 2
            if try_scale(mid) is None:
                hi = mid
            else:
                lo = mid
        return lo, try_scale(lo)

    def mark_seams(self, mesh):
        # Edge flags are useful independently: e.g. one sewn hem edge can also
        # carry a UV cut. Match UV ends by mesh vertex, not face winding.
        edges = {}
        for face, role, (chart, coords) in zip(self.faces, self.roles, self.parameters):
            for i, a in enumerate(face):
                j = (i+1) % len(face)
                b = face[j]
                key = (min(a,b), max(a,b))
                pair = (coords[i], coords[j]) if a < b else (coords[j], coords[i])
                edges.setdefault(key, []).append((chart, role, pair))
        flags = []
        for edge in mesh.edges:
            entries = edges[tuple(sorted(edge.vertices))]
            flag = 1 if len(entries)==1 else 0
            if len(entries)==2:
                a,b = entries
                if a[0]!=b[0] or a[2]!=b[2]:
                    flag |= 2
                if a[1]!=b[1]:
                    flag |= 4
            edge.use_seam = bool(flag)
            flags.append(flag)
        layer = mesh.attributes.new('construction_seam','INT','EDGE')
        layer.data.foreach_set('value', flags)

    def finish(self, name, template):
        mesh = bpy.data.meshes.new(name + " pattern")
        mesh.from_pydata([tuple(v / 1000 for v in pt) for pt in self.verts], [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj['garment_template'] = template
        obj['garment_regions'] = json.dumps(list(self.regions))
        for region in self.regions:
            mesh.materials.append(bpy.data.materials.new(name + " | " + region))
        surface = mesh.attributes.new("surface", "INT", "FACE")
        surface.data.foreach_set("value", self.roles)
        mesh.polygons.foreach_set("material_index", self.roles)
        for f in mesh.polygons:
            f.use_smooth = True
        scale, offsets = self.pack()
        mm = []
        atlas = []
        for chart, coords in self.parameters:
            x, y = offsets[chart]
            for u, v in coords:
                mm.extend((u, v))
                atlas.extend((x + u*scale, y + v*scale))
        for layer, coords in (("UV0", atlas), ("ClothMM", mm), ("FabricUV", [v / 100 for v in mm])):
            uv = mesh.uv_layers.new(name=layer)
            uv.data.foreach_set('uv', coords)
        mesh.uv_layers.active_index = 0
        mesh.uv_layers[0].active_render = True
        self.mark_seams(mesh)
        obj['construction_seam_flags'] = '1=open cut, 2=paired UV edges sharing mesh vertices, 4=surface join'
        return obj


def measure(recipe):
    raw = recipe.get("measurements_mm", {})
    h = float(raw.get("height", DEFAULTS["height"]))
    result = {k: float(raw.get(k, v * h / DEFAULTS["height"])) for k, v in DEFAULTS.items()}
    if any(not (1 < v < 4000) for v in result.values()):
        raise ValueError("Body measurements must be finite millimetres between 1 and 4000.")
    if not .36*h < result['inseam'] < .56*h:
        raise ValueError("Check the inseam in mm, measured from the crotch to the floor.")
    return result


def sport_top(pat, m, options):
    h, bust = m["height"], m["bust"]
    lower = .686 * h
    rb = option(options, 'underband_height_mm', .028*h, 12, .033*h)
    strap_width = option(options, 'strap_width_mm', .0057*h, 4, 22)
    under = .72 * bust + .28 * m['waist']
    count = 80

    def upper(t):
        # The upper edge rises to the outer front cups and dips at centre back.
        c = cos(t)
        front = max(c, 0)
        peak = exp(-((abs((t+pi) % tau-pi)-.76)/.30)**2)
        return h * (.758 + .017*front + .024*peak - .033*max(-c,0)**2)

    def pt(t, z):
        a, b = radii(under, .72)
        a2, b2 = radii(bust, .76)
        volume = smooth((z-lower-.02*h)/(.053*h))
        x = sin(t) * lerp(a, a2, volume)
        y = -cos(t) * lerp(b, b2, volume)
        if cos(t)>0:
            cup = exp(-((abs(x)-.50*a2)/(.34*a2))**2)
            shape = exp(-((z-.747*h)/(.035*h))**2)
            y -= h * (.015*cup - .002*(1-cup)) * shape * volume * cos(t)**2
        return Vector((x,y,z))

    def row(alpha, region):
        out=[]
        for i in range(count):
            t=tau*i/count
            end=upper(t)
            band_z=lower+rb
            if region=="band":
                z=lerp(lower,band_z,alpha)
            elif region=="body":
                z=lerp(band_z,end-5,alpha)
            else:
                z=lerp(end-5,end,alpha)
            out.append(pt(t,z))
        return out

    band = [row(f,'band') for f in (0,.07,.5,.93,1)]
    body = [row(i/9,'body') for i in range(10)]
    binding = [row(f,'binding') for f in (0,.5,1)]
    pat.panel(band+body[1:]+binding[1:],
              lambda j,i: 'underband' if j<len(band)-1 else 'body' if j<len(band)+len(body)-2 else 'binding')
    # Four flat straps pass over the shoulders. The inner pair runs to the
    # opposite back anchor. Separate layers at their crossing prevent z fighting.
    for side in (-1,1):
        for cross in (False,True):
            front_angle=side*(.67 if cross else .88)
            back_angle=side*(2.41 if cross else 2.31)*(-1 if cross else 1)
            begin=pt(front_angle,upper(front_angle)-2)
            end=pt(back_angle,upper(back_angle)-2)
            shoulder_x=side*bust*(.146 if cross else .170)
            top=Vector((shoulder_x,0,.833*h + (1 if cross else 0)))
            front_len=abs(begin.y)
            back_len=end.y
            centers=[]
            for i in range(49):
                u=i/48
                if u<=.5:
                    a=u*pi
                    w=sin(a)
                    centers.append(Vector((lerp(begin.x,top.x,w), -front_len*cos(a),
                                           lerp(begin.z,top.z,w))))
                else:
                    a=(u-.5)*pi
                    s=1-cos(a)
                    x=lerp(top.x,end.x,s)
                    y=back_len*sin(a)
                    if cross:
                        y+= h*(.024 if side>0 else .022) * sin(pi*s)
                    centers.append(Vector((x,y,lerp(top.z,end.z,s))))
            rows=[]
            for i,c in enumerate(centers):
                tangent=(centers[min(48,i+1)]-centers[max(0,i-1)]).normalized()
                # X across the ribbon, projected perpendicular to its center line.
                across=(Vector((1,0,0))-tangent*tangent.x).normalized()
                span=strap_width*(.92 if cross else 1)
                rows.append([c+across*span*k for k in (-.5,0,.5)])
            pat.panel(rows,'straps',closed=False)


def leg_radii(m, z):
    length=m['inseam']
    fraction=z/length
    # Circumferences and anterior offsets at ankle, calf, patella and thigh.
    g=m['hip']
    return sample([
        (0, .077*g, .037*g, .047*g, 0), (.11,.078*g,.037*g,.047*g,0),
        (.24,.085*g,.048*g,.057*g,.010*g), (.37,.095*g,.061*g,.067*g,.013*g),
        (.51,.102*g,.054*g,.057*g,0), (.58,.103*g,.049*g,.059*g,-.003*g),
        (.68,.102*g,.064*g,.080*g,-.001*g), (.85,.103*g,.082*g,.099*g,.003*g),
        (1.15,.110*g,.103*g,.122*g,.008*g)], fraction)


def leg_ring(m, z, side, count, clearance=0):
    cx,rx,ry,cy=leg_radii(m,z)
    return [Vector((side*(cx+(rx+clearance)*sin(tau*i/count)),
                    cy-(ry+clearance)*cos(tau*i/count),z)) for i in range(count)]


def leggings(pat,m,options):
    h,cr,hip=m['height'],m['inseam'],m['hip']
    count=64
    half=count//2
    join_z=cr+.041*h
    waist_z=cr+.161*h
    hem_z=option(options,'ankle_height_mm',.095*cr,.055*cr,.45*cr)
    band_h=option(options,'waistband_height_mm',.055*h,20,min(110,.072*h))
    rx,ry=radii(hip*.967,.76)
    hip_rx,hip_ry=radii(hip,.75)
    rows_by_side={}
    for side in (-1,1):
        landmarks=[cr*f for f in (.12,.18,.24,.30,.37,.43,.49,.51,.54,.58,.59,.63,.68,.75,.80,.85) if cr*f>hem_z+3]
        rows=[leg_ring(m,z,side,count) for z in [hem_z,hem_z+3,*landmarks]]
        joint=[]
        for i in range(count):
            t=tau*i/count
            # The shared front-to-back crotch seam joins both leg tubes. The
            # two exposed outer arcs form the entire lower boundary of the hip.
            if i<=half:
                joint.append(Vector((side*rx*sin(t), -ry*cos(t)+.008*hip,join_z)))
            else:
                joint.append(Vector((0,-ry*cos(t)+.008*hip,join_z-(join_z-cr)*(-sin(t))**1.25)))
        start=rows[-1]
        for step in range(1,9):
            f=step/8
            rows.append([a.lerp(b,f) for a,b in zip(start,joint)] if step<8 else joint)
        pat.panel(rows, 'body', reverse=side<0)
        rows_by_side[side]=joint
    rows=[rows_by_side[1][:half+1] + rows_by_side[-1][half-1:0:-1]]
    wx,wy=radii(m['waist'],.75)
    band_low=waist_z-band_h
    torso=[(join_z,rx,ry), (cr+.062*h,hip_rx*.992,hip_ry*.99),
           (cr+.078*h,hip_rx,hip_ry), (cr+.093*h,hip_rx*.985,hip_ry*.984),
           (cr+.119*h,lerp(hip_rx,wx,.36),lerp(hip_ry,wy,.36)),
           (cr+.141*h,lerp(hip_rx,wx,.76),lerp(hip_ry,wy,.76)), (waist_z,wx,wy)]
    # Place waistband loops in curved height coordinates. Vary the curves
    # monotonically from the pelvic join to the waistband, so short or deep
    # bands remain real geometric regions without overlapping the next loop.
    levels=sorted(set([band_low-2,band_low,band_low+2,waist_z-3,waist_z]
                      +[lerp(join_z,band_low,i/6) for i in range(1,6)]
                      +[lerp(band_low,waist_z,i/5) for i in range(1,5)]))
    for z in levels:
        r=[]
        dip=smooth((z-join_z)/(band_low-join_z)) if z<=band_low else 1-smooth((z-band_low)/band_h)
        for i in range(count):
            t=tau*i/count
            curve=(.005*max(cos(t),0)**2+.013*max(-cos(t),0)**4)*h*dip
            local_z=z-curve
            ax,by=sample(torso,local_z)
            lip=.9*exp(-((z-band_low-2)/2.6)**2)
            r.append(Vector(((ax+lip)*sin(t),-(by+lip)*cos(t)+.008*hip*(1-(z-join_z)/(waist_z-join_z)),local_z)))
        rows.append(r)
    pat.panel(rows,lambda j,i:'waistband' if levels[j]>band_low+.01 else 'body')


def knee_socks(pat,m,options):
    count=48
    length=m['foot_length']
    cr=m['inseam']
    cuff_top=option(options,'sock_height_mm',.552*cr,.40*cr,.75*cr)
    cuff_h=option(options,'cuff_height_mm',.038*m['height'],15,min(130,.30*cr))
    cuff_bottom=cuff_top-cuff_h
    cx=leg_radii(m,cr*.11)[0]
    for side in (-1,1):
        rows=[]
        # Sections rotate from vertical through the instep to horizontal.
        # Smooth changes in centre and diameter shape the heel, arch and toe box.
        for y,z,rx,depth,angle,toe in [
                (-.743,.073,.098,.038,0,1),(-.724,.078,.147,.054,0,.9),
                (-.670,.089,.176,.070,0,.6),(-.585,.101,.189,.084,0,.22),
                (-.46,.108,.189,.092,2,0),(-.32,.122,.164,.104,5,0),
                (-.20,.146,.148,.122,14,0),(-.093,.168,.149,.152,26,0),
                (-.025,.184,.153,.18,43,0),(.037,.212,.152,.205,57,0),
                (.048,.258,.149,.213,72,0)]:
            a=angle*pi/180
            row=[]
            for i in range(count):
                t=tau*i/count
                foot_x=(rx*sin(t)-.026*toe)*length
                yy=(y-depth*sin(a)*cos(t)+.058*toe*(.5+.5*sin(t)))*length
                zz=(z+depth*cos(a)*cos(t))*length
                row.append(Vector((side*(cx+foot_x),yy,max(.012*length,zz))))
            rows.append(row)
        # Match the shin section just below the usual trouser hem. The instep
        # is offset forwards, whereas a vertical leg chart is centred on the ankle.
        rows.append(leg_ring(m,.302*length,side,count,2.8))
        foot_end=len(rows)-1
        # A continuous tube from ankle to cuff covers the lower leg of the
        # leggings. Both templates derive leg position from the same landmarks.
        ankle=max(cr*.095,.335*length)
        levels=[lerp(ankle,cuff_bottom,i/12) for i in range(12)]
        levels += [cuff_bottom, cuff_bottom+2, lerp(cuff_bottom,cuff_top,.4),
                   lerp(cuff_bottom,cuff_top,.8),cuff_top-2,cuff_top]
        for z in levels:
            rows.append(leg_ring(m,z,side,count,2.8 if z<cuff_bottom else 3.5))
        def role(j,i):
            if j<3:return 'toe'
            if 5<=j<foot_end and cos(tau*(i+.5)/count)<-.18:return 'heel'
            if j>=foot_end+13:return 'cuff'
            return 'body'
        pat.panel(rows,role,reverse=side<0)
        pat.toe_cap(rows[0],side)


def pleated_skirt(pat,m,options):
    h=m['height']
    waist_z=m['inseam']+.161*h
    length=float(options.get('length_mm',.232*h))
    folds=int(options.get('pleats',24))
    if not .09*h<=length<=.56*h or not 8<=folds<=64:
        raise ValueError('Skirt length or pleat count outside the template range.')
    # Knife pleats have broad outward-facing panels and a narrow return.
    depth=(.68,1,.76,.37,-.94,-.72,.08,.45)
    count=len(depth)*folds
    rows=[]
    wx,wy=radii(m['waist']+12,.75)
    hx,hy=radii(m['hip']+45,.76)
    hem_h=min(25,.12*length)
    band_h=min(.1*length,36)
    for d in (length,length-4,length-hem_h,.76*length,.55*length,.36*length,
              .22*length,band_h+2,band_h,band_h-2,.5*band_h,2,0):
        f=d/length
        flare=smooth((d-band_h)/(.46*length))
        expand=smooth(d/(.52*length))
        r=[]
        for i in range(count):
            t=tau*i/count
            phase=i%len(depth)
            amplitude=.025*m['hip']*flare
            ripple=amplitude*depth[phase]
            fullness=.069*m['hip']*f**1.4
            ax=lerp(wx,hx,expand)+fullness+ripple
            ay=lerp(wy,hy,expand)+.8*fullness+ripple
            r.append(Vector((ax*sin(t),-ay*cos(t),waist_z-d+.003*h*flare*depth[phase])))
        rows.append(r)
    pat.panel(rows,lambda j,i:'hem' if j<2 else ('waistband' if j>=8 else 'body'))


def build_templates(recipe):
    """Build the supported clothing items, preserving scene objects and selection."""
    m=measure(recipe)
    built={}
    for item in recipe['garments']:
        template=item['template']
        if template not in TEMPLATES:
            continue
        default,regions=TEMPLATES[template]
        name=item.get('name',default)
        if name in built or bpy.data.objects.get(name) is not None:
            raise ValueError('Choose an unused garment object name: '+name)
        pattern=PatternMesh(regions)
        if template=='pleated_skirt':
            pleated_skirt(pattern,m,item)
        else:
            {'sport_top':sport_top,'leggings':leggings,'knee_socks':knee_socks}[template](pattern,m,item)
        built[name]=pattern.finish(name,template)
    return built
