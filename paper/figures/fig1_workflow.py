"""Fig. 1 - workflow of MorphoVolc 2.0 with the two rim presets used in the benchmark.
Short boxes, no numeric thresholds (Section 2.5, Supplementary Table S1). Arrows join the
lower edge of a box to the upper edge of the next; the criterion-rim box enters
'Measurement' from the side."""
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.transforms import Bbox
import common, style, layout

LIGHT_GREY, LIGHT_AUTO, LIGHT_CRIT = '#eeeeee', '#d6e6f3', '#f7dccb'


class Box:
    def __init__(self, ax, x, y, w, h, text, fc, fs=6.3):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.patch = FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle='round,pad=0,rounding_size=0.012',
                                    fc=fc, ec='0.25', lw=0.7, transform=ax.transAxes)
        ax.add_patch(self.patch)
        self.text = ax.text(x, y, text, ha='center', va='center', fontsize=fs, transform=ax.transAxes)

    top = property(lambda b: b.y + b.h / 2)
    bottom = property(lambda b: b.y - b.h / 2)
    left = property(lambda b: b.x - b.w / 2)
    right = property(lambda b: b.x + b.w / 2)


def arrow(ax, p0, p1, color='0.25'):
    a = FancyArrowPatch(p0, p1, transform=ax.transAxes, arrowstyle='-|>', mutation_scale=7, lw=0.7, color=color,
                        shrinkA=0, shrinkB=0)
    a.set_gid('arrow'); ax.add_patch(a)


def down(ax, b0, b1, x=None, x1=None):
    """From the lower edge of b0 to the upper edge of b1."""
    arrow(ax, (x if x is not None else b0.x, b0.bottom), (x1 if x1 is not None else (x if x is not None else b1.x), b1.top))


def main(cfg):
    fc = cfg['figures']['fig1_workflow']
    fig = plt.figure(figsize=style.figsize(fc))
    ax = fig.add_axes([0, 0, 1, 1]); ax.axis('off')
    xc, W, H = 0.39, 0.66, 0.075
    t1 = Box(ax, xc, 0.95, W, H, 'DEM tile (GeoTIFF)', LIGHT_GREY)
    t2 = Box(ax, xc, 0.84, W, H, 'Step 1: reprojection to the UTM zone of the tile center', LIGHT_GREY)
    t3 = Box(ax, xc, 0.73, W, H, 'GVP type → rim preset and parameters;   GVP location → seed', LIGHT_GREY)
    down(ax, t1, t2); down(ax, t2, t3)
    xl, xr, LW, BH = 0.225, 0.555, 0.30, 0.085
    ys = [0.585, 0.465, 0.345, 0.225]
    L = ['Continental preset:\nelevation contour (summit isoline)',
         'Degenerate? (touches the tile edge or\nencloses no depression); if not: rim',
         'Depression filling,\ncontinental test',
         'Accepted: rim = depression\nRejected: contour kept']
    R = ['Shield preset: slope-based detector\nin the search region (edifice base)',
         'Degenerate? (small and irregular);\nif not: rim',
         'Depression filling,\nshield test',
         'Accepted: rim = depression\nRejected: adaptive elevation contour']
    fills = [LIGHT_AUTO, 'white', LIGHT_AUTO, 'white']
    lanes = []
    for x, labels in ((xl, L), (xr, R)):
        boxes = [Box(ax, x, y, LW, BH, t, f, fs=6.0) for y, t, f in zip(ys, labels, fills)]
        for b0, b1 in zip(boxes[:-1], boxes[1:]):
            down(ax, b0, b1)
        lanes.append(boxes)
    down(ax, t3, lanes[0][0], x=xl); down(ax, t3, lanes[1][0], x=xr)
    meas = Box(ax, (xl + xr) / 2, 0.085, (xr - xl) + LW, H,
               'Measurement: area, equivalent diameter, depths, volume (Fig. 3)', LIGHT_GREY)
    down(ax, lanes[0][-1], meas, x=xl); down(ax, lanes[1][-1], meas, x=xr)
    crit = Box(ax, 0.875, 0.085, 0.215, 0.13,
               'Where automatic closure stops:\nreference rim from an explicit\ncriterion, a published outline\nor an operator tracing\n(GeoJSON import)',
               LIGHT_CRIT, fs=5.9)
    arrow(ax, (crit.left, crit.y), (meas.right, meas.y), color=style.C['criterion'])
    # every text inside its own box
    r = layout._renderer(fig)
    issues = []
    for b in [t1, t2, t3, meas, crit] + lanes[0] + lanes[1]:
        tb = b.text.get_window_extent(r); pb = b.patch.get_window_extent(r)
        if not (tb.x0 >= pb.x0 + 1 and tb.x1 <= pb.x1 - 1 and tb.y0 >= pb.y0 + 1 and tb.y1 <= pb.y1 - 1):
            issues.append(f'text "{b.text.get_text()[:30]}" exceeds its box')
    issues += layout.check_figure(fig)
    style.save(fig, common.Path(cfg.path('out_dir')), fc['file'])
    return {}, issues


if __name__ == '__main__':
    print(main(common.cli_config()))
