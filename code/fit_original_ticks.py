# 反推原版圭表刻线读数模型（无 scipy：φ 网格 + (y0,H) 线性最小二乘闭式解）
import numpy as np

ticks = np.array([97.8, 109.94, 134.69, 146.85, 171.31, 183.26, 208.04, 220.0])
n = len(ticks)
EPS = np.radians(23.4393)

def dec(lam_deg):
    lam = np.radians(np.asarray(lam_deg, dtype=float))
    return np.degrees(np.arcsin(np.sin(EPS) * np.sin(lam)))

# ---- 候选 λ 分配（夏→冬，y 升序）----
LAM_SETS = {
    'A 90,105,135,150,180,210,240,270': [90, 105, 135, 150, 180, 210, 240, 270],
    'B 90,120,135,150,180,210,240,270': [90, 120, 135, 150, 180, 210, 240, 270],
    'C 等间隔22.5°':                     [90, 112.5, 135, 157.5, 180, 202.5, 225, 247.5],
    'D 节(90,105,135,165,195,225,255,270)': [90, 105, 135, 165, 195, 225, 255, 270],
    'E 每30°(75..285)':                  [75, 105, 135, 165, 195, 225, 255, 285],
}

# ---- 模型：正午 h=0；上午10点 h=-30°（取影尖北坐标）----
def tip_north(phi_deg, delta_deg, h_deg, H):
    phi = np.radians(phi_deg); d = np.radians(delta_deg); h = np.radians(h_deg)
    sup = np.sin(phi)*np.sin(d) + np.cos(phi)*np.cos(d)*np.cos(h)      # sin(高度角)
    nort = np.sin(phi)*np.cos(d)*np.cos(h) - np.cos(phi)*np.sin(d)     # 影的北向分量/H
    return H * nort / sup

def fit_grid(t_vals, phi_lo=1.0, phi_hi=70.0, step=0.05):
    """对固定 tan/比值向量 t，求 min ||ticks - y0 - H*t||：2 元线性 LSQ 闭式。"""
    best = None
    phis = np.arange(phi_lo, phi_hi + 1e-9, step)
    for phi in phis:
        t = t_vals(phi)
        # 设计矩阵 X=[1, t]，解 beta
        S00 = n;      S01 = t.sum();  S11 = (t*t).sum()
        T0  = ticks.sum(); T1 = (ticks*t).sum()
        det = S00*S11 - S01*S01
        if abs(det) < 1e-9: continue
        y0 = ( T0*S11 - T1*S01) / det
        H  = (-T0*S01 + T1*S00) / det
        if H <= 1: continue
        r = ticks - y0 - H*t
        rms = float(np.sqrt((r*r).mean()))
        if best is None or rms < best[0]:
            best = (rms, phi, y0, H)
    return best

print('='*78)
print('【模型1】正午读数  y = y0 + H·tan(φ − δ(λ))')
for name, lams in LAM_SETS.items():
    d = dec(lams)
    t = lambda phi: np.tan(np.radians(phi - d))
    rms, phi, y0, H = fit_grid(t)
    pred = y0 + H*np.tan(np.radians(phi - d))
    print(f'{name:42s} φ={phi:6.2f}° y0={y0:7.2f} H={H:7.2f} RMS={rms:6.3f}')
    print('    预测:', np.round(pred, 2))

print()
print('='*78)
print('【模型2】上午10点读数（h=-30°，影尖北向坐标）')
for name, lams in LAM_SETS.items():
    d = dec(lams)
    t = lambda phi: tip_north(phi, d, -30.0, 1.0)
    rms, phi, y0, H = fit_grid(t)
    pred = y0 + H*t(phi)
    print(f'{name:42s} φ={phi:6.2f}° y0={y0:7.2f} H={H:7.2f} RMS={rms:6.3f}')
    print('    预测:', np.round(pred, 2))

print()
print('='*78)
print('【模型0】均匀网格假说（无拟合）：8 线成 4 对，对心间距')
mid = [(ticks[i]+ticks[i+1])/2 for i in (0,2,4,6)]
print('对内间隙:', np.round(np.diff(ticks)[[0,2,4,6]],2))
print('对心:', np.round(mid,2), ' 对心间距:', np.round(np.diff(mid),2))
print('文字标签 y=[85.77,122.62,159.24,196.01,232.62] 间距:',
      np.round(np.diff([85.77,122.62,159.24,196.01,232.62]),2))
print('对心 vs 标签: 每个对心是否落在两标签正中间？')
lbl = np.array([85.77,122.62,159.24,196.01,232.62])
lm = (lbl[:-1]+lbl[1:])/2
print('标签中点:', np.round(lm,2))
