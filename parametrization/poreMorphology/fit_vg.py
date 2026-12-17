import numpy as np 
import porespy as ps
import matplotlib.pyplot as plt
from pathlib import Path
import pandas as pd 
from scipy.optimize import curve_fit
import sys


FIG_DIR = Path(__file__).parent / "figures"   #figures go to poreMorphology/figures, wherever python is launched from
FIG_DIR.mkdir(exist_ok=True)

inputs = ["radius", "vf", "n", "sigma", "theta_w", "px_per_radius"]
n_bins = 10       # equal S bins of the balanced sampling (not given by Maier)
n_draws = 50      # number of seeds of the balanced sampling
# Maier et al. 2025, Table 4, PEG: (pc0 = 1/alpha [Pa], n) of the same yarn, for comparison
MAIER = {"f256": (1/0.000407, 4.32),
         "f128_phi0856": (1/0.000605, 4.48),
         "f128": (1/0.000605, 4.48)}


def load_files(files, inputs): 
    first = np.load(files[0])
    S_list =[]
    pc_list =[]

    for file in files : 
        d = np.load(file)
        for key in inputs :
            if d[key] != first[key]: 
                raise ValueError(f" File {file.name} as different {key} compared to the first file")
        S_list.append(d["S"])
        pc_list.append(d["pc"])
    return S_list, pc_list, first
    
def plot_clouds(S_list, pc_list,config_name, sample=None, fits =None, fig_dir=FIG_DIR): 
    fig, ax = plt.subplots()
    for S, pc in zip(S_list, pc_list):
        ax.plot(S, pc, color='grey', alpha=0.3, linewidth=0.5)
    if sample is not None :
        ax.plot(sample["S"], sample["pc"], marker='.', linestyle="none", color='black', markersize=2, label="balanced sample")
    if fits is not None:
        S_curve = np.linspace(0.001, 0.999, 200)
        for label, pc0, n, color, linestyle in fits:    # one tuple per curve: (label, pc0, n, color, linestyle)
            pc_curve = 10**vg_log_pc(S_curve, pc0, n)
            ax.plot(S_curve, pc_curve, color=color, linestyle=linestyle, linewidth=1.5, label=label)
    ax.set_xlim(0, 1.1)
    ax.set_yscale('log')
    ax.set_xlabel("Water saturation [-]")
    ax.set_ylabel("Capillary pressure pc [Pa]")
    ax.set_title(config_name)
    if fits is not None: 
        ax.legend() 
        fig.savefig(fig_dir / f"fit_{config_name}.png", dpi=150)
    else: 
        fig.savefig(fig_dir / f"ensemble_{config_name}.png", dpi=150)
    plt.close(fig)     # frees the figure (a loop over many yarns would keep them all open)

def vg_log_pc(S,pc0,n): 
    m = 1 - 1/n 
    pc = pc0*(S**(-1/m)-1)**(1/n)
    return np.log10(pc)

def make_table(S_list, pc_list ):     #one table with all case config points in it, each row a point (S, pc)
    S_list = np.concatenate(S_list)     #joins the n REV arrays into one long array
    pc_list = np.concatenate(pc_list)
    df = pd.DataFrame({"S": S_list, "pc":pc_list}) #Each dictionary key becomes a column name
    df["log_pc"]= np.log10(df["pc"])        # add the log10 colum for the fit 
    print(len(df))
    df = df[(df["S"] > 0) & (df["S"] < 1)]     # keep only the rows with 0 < S < 1
    print(len(df))
    return df 

def balanced_sample(df, n_bins, seed):   #cut the S range into bins of equal width, then draw the same number of points from each bin. Each part of the curve then weighs the same in the fit.

    edges = np.linspace(0, 1, n_bins+1)
    df["bin"] = pd.cut(df["S"], bins=edges)            #looks at each S and writes the interval it falls  
    k = df.groupby("bin", observed=True).size().min()  # counts the points per bin and takes the smallest count
    sample = df.groupby("bin", observed=True).sample(n=k, random_state=seed) 
    return sample, k 

def fit_vg(sample):              #trouve pc0 et n a partir de la courbe Pc(s) (en log10 pour pas biaisé vers les hautes valeurs) formé par les points samplé avant
    popt, pcov = curve_fit(vg_log_pc, sample["S"], sample["log_pc"], p0=[2000, 4], bounds=([100, 1.01], [1e5, 20]))
    return popt[0], popt[1]  #(pc0 and n)

def fit_many(df, n_bins, n_draws):    # the balanced sampling + fit repeated with seeds 0 .. n_draws-1: spread of pc0 and n due to the draw
    pc0_list = []
    n_list = []
    for seed in range(n_draws):
        sample, k = balanced_sample(df, n_bins, seed)
        pc0, n = fit_vg(sample)
        pc0_list.append(pc0)
        n_list.append(n)
    return np.array(pc0_list), np.array(n_list)

def mean_pc_at_S(S_list, pc_list, S_grid) : 
    log10_pc =[]
    for S, pc in zip(S_list, pc_list):
        index = np.searchsorted(S, S_grid, side="left")  #returns, for every s at once, the first index with S[j] ≥ s.
        pressures = pc[index]
        log10_pc.append(np.log10(pressures)) 
    return np.mean(log10_pc, axis=0)

def fit_mean_pc(S_list, pc_list, S_grid): 
    log10pc = mean_pc_at_S(S_list=S_list, pc_list=pc_list, S_grid=S_grid)
    df = pd.DataFrame({"S": S_grid, "log_pc":log10pc})
    pc0, n = fit_vg(df)
    return pc0, n, log10pc



if __name__ == "__main__":

    config_name = sys.argv[1] if len(sys.argv) > 1 else "f256"   # results folder: python fit_vg.py <config_name>, default f256
    RES_DIR = Path(__file__).parent / "results" / config_name
    if (RES_DIR / "revs").exists():          # folders of run_yarn.py keep their REVs in revs/
        RES_DIR = RES_DIR / "revs"
    files = sorted(RES_DIR.glob("rev_*.npz"))    #glob finds every name matching the pattern (* = anything) et sorted puts them in seed order.

    S_list, pc_list, first = load_files(files, inputs)
    #print(len(files))
    #print(sum(len(pc) for pc in pc_list))
    # key in inputs: 
        #print(f"{key}= {first[key]}")

    #plot_clouds(S_list=S_list,pc_list=pc_list, config_name=config_name)

    df = make_table(S_list=S_list, pc_list=pc_list)
    #print(df["S"].describe()) #donne les quartiles, l'immense majorité des points est à des basses saturation --> balanced sampling with pandas

    sample, k = balanced_sample(df=df , n_bins=n_bins, seed=42)     # one draw, for the points on the figure
    #print(sample["S"].describe())
    #print(len(sample))

    pc0s, ns = fit_many(df, n_bins=n_bins, n_draws=n_draws)       # stage F: the fit over n_draws seeds
    pc0, n = pc0s.mean(), ns.mean()
    pc0_M, n_M = MAIER[config_name]
    print(f"{config_name}, {n_bins} bins, {k} points per bin, {n_draws} draws:")
    print(f"  pc0 = {pc0:.0f} +- {pc0s.std():.0f} Pa (Maier {pc0_M:.0f}, {100*(pc0/pc0_M - 1):+.1f} %)")
    print(f"  n   = {n:.3f} +- {ns.std():.3f}    (Maier {n_M:.2f}, {100*(n/n_M - 1):+.1f} %)")

    # mean pc at a given S, on a uniform S grid
    S_grid = (np.arange(100) + 0.5) / 100        # centres of 100 equal S bins (0.005 ... 0.995): equal weight in S, inside (0, 1)
    pc0_a, n_a, log_pc_a = fit_mean_pc(S_list, pc_list, S_grid) 
    show = [10, 50, 90]                          # grid points S 0.105, 0.505, 0.905
    print("  S                      " + "".join(f"{s:>8.3f}" for s in S_grid[show]))
    print("  (a) mean pc [Pa]       " + "".join(f"{p:8.0f}" for p in 10**log_pc_a[show]))
    print("  balanced fit pc [Pa]   " + "".join(f"{p:8.0f}" for p in 10**vg_log_pc(S_grid[show], pc0, n)))
    print(pc0_a,n_a)
    #
    fits = [(f"My fit, {n_bins} bins, mean of {n_draws} draws", pc0, n, "tab:blue", "-"),
            ("Maier Table 4", pc0_M, n_M, "tab:orange", "--"),
            ("Fit based on average value of Pc at each S", pc0_a, n_a, "tab:green", "-")]
    plot_clouds(S_list=S_list, pc_list=pc_list, config_name=config_name, sample=sample, fits=fits)