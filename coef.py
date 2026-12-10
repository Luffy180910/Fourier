# 来源：知乎 金翰文 https://www.zhihu.com/question/363153183/answer/3056451037
# 从 SVG 闭合路径计算傅里叶系数 c_n，并保存为 manim 场景读取的 txt。
#
# 用法：
#   python coef.py                    # music.svg -> music.txt
#   python coef.py my.svg my.txt      # 其他 SVG
#   python coef.py music.svg music.txt --preview   # 另外用 matplotlib 画预览图 preview.png
import sys

import numpy as np


def svg_to_coef(path_to_file,nvec=2000,npoint=10000,npath=0,conj=True,reverse=False):
    import svgpathtools
    import numpy as np
    path,_=svgpathtools.svg2paths(path_to_file)
    path=path[npath]

    points=np.linspace(0,1,npoint,endpoint=False)
    pathvals=np.zeros_like(points,dtype="complex")
    pathlength=path.length()
    if reverse:
        for i in range(len(points)):
            pathvals[i]=path.point(path.ilength(pathlength-pathlength*points[i]))
    else:
        for i in range(len(points)):
            pathvals[i]=path.point(path.ilength(pathlength*points[i]))
    if conj==True:
        pathvals=np.conj(pathvals).copy()
    coefs=list(range(nvec // 2, -nvec// 2, -1))
    coefs.sort(key=abs)
    fourier_coef=np.zeros(nvec,dtype="complex")
    points*=2*np.pi
    for i in range(len(coefs)):
        coef=coefs[i]
        exponent=np.exp(1j*coef*points)
        fourier_coef[i]=np.trapz(np.multiply(exponent,pathvals),points)/(2*np.pi)
    coefs=np.array(coefs)
    return coefs,fourier_coef

#Plot coef can plot coefficients as the fourier sum path
def plot_coef(coefs,fourier_coef,npoint=10000,endpoint=True):
    import matplotlib.pyplot as plt
    points=np.linspace(0,2*np.pi,npoint,endpoint=endpoint)
    vals=np.zeros_like(points,dtype="complex")
    for i in range(len(coefs)):
        vals=vals+fourier_coef[i]*np.exp(1j*coefs[i]*points)
    plt.plot(vals.real[:npoint//5],vals.imag[:npoint//5],"r-",linewidth=1,)
    plt.plot(vals.real[npoint//5:],vals.imag[npoint//5:],"b-",linewidth=1,)
    #plt.plot([vals.real[0],vals.real[100]],[vals.imag[0],vals.imag[100]],"r-")
    #plt.plot([vals.real[100],vals.real[200]],[vals.imag[100],vals.imag[200]],"g-")
    #plt.plot([vals.real[200],vals.real[300]],[vals.imag[200],vals.imag[300]],"b-")

def save_coef(coefs,fourier_coef,file_path):
    f=open(file_path,"w")
    for i in range(len(coefs)):
        f.write("{} {}".format(coefs[i],fourier_coef[i]))
        if i<len(coefs)-1:
            f.write("\n")
    f.close()


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    svg_file = args[0] if len(args) > 0 else "music.svg"
    out_file = args[1] if len(args) > 1 else "music.txt"

    coefs, fourier_coef = svg_to_coef(svg_file)
    save_coef(coefs, fourier_coef, out_file)
    print(f"已保存 {len(coefs)} 个系数到 {out_file}")

    if "--preview" in sys.argv:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        plot_coef(coefs[:200], fourier_coef[:200])
        plt.gca().set_aspect("equal")
        plt.savefig("preview.png", dpi=120)
        print("预览图已保存到 preview.png（前 200 个向量）")
