# Ek figürler (7–15): rapora hazır altyazılar

Üretim: `python src/figurler_ek.py` (tek figür: `--yalniz fig9`). Sayılar kayıtlı çıktılardan okunur. PDF'ler vektördür, LaTeX'te onları kullanın; PNG'ler 600 DPI.

```latex
\begin{figure}[htbp]
  \centering
  \includegraphics[width=\textwidth]{Images/fig8_error_decomposition.pdf}
  \caption{...}
  \label{fig:decomposition}
\end{figure}
```

| Dosya | Önerilen yer | Altyazı (İngilizce) |
|---|---|---|
| `fig7_system_architecture` | Bölüm 4 | System architecture of OliveCast-TR. Solid arrows show data flow; dashed arrows show steps run by the daily GitHub Actions workflow. The forecast step runs only if all leakage tests pass. |
| `fig8_error_decomposition` | Bölüm 6 | Decomposition of district Ton WAPE. Forecasts are rescaled so that the national (17-province) total, or each provincial total, equals the actual value; what remains is allocation error. (a) By year at 1 June. (b) 14-year means by cutoff. With TÜİK's second estimate the error (0.360) is close to that of a known national total (0.352); knowing provincial totals would lower it to 0.219. |
| `fig9_experiment_effects` | Bölüm 6 | Paired change in 14-year mean yield wMAPE at 1 June for alternative data, features, training choices and model structures, each against its own reference. Bars are 95% intervals ($\pm1.96$ SE over years); open markers have no stored SE. No interval lies entirely below zero. The first TÜİK estimate improves yield wMAPE but not Ton WAPE ($+0.0085$). |
| `fig10_province_year_error` | Bölüm 6 | Ratio of forecast to actual provincial output by province and harvest year (log scale; red: over-forecast, blue: under-forecast). (a) 1 June, model only. (b) 1 November, calibrated to TÜİK's second estimate. |
| `fig11_forecast_maps` | Bölüm 6 | District forecasts for harvest 2026 (142 districts). (a) Yield per bearing tree. (b) Forecast output relative to 2025. Districts merged into one unit share that unit's yield. |
| `fig12_feature_attribution` | Bölüm 6 | Model attribution. (a) Mean absolute SHAP value of the 15 leading features, 1 June model. (b) Tree-weighted mean 2026 forecast: base value, TreeSHAP contributions by driver group, and calibration to TÜİK's second estimate. |
| `fig13_chilling_cmip6` | Bölüm 6 | Winter chilling. (a) Observed hours below 7.2 °C, mean and interquartile range of 123 units. (b) Share of output in units whose mean chilling falls below 520 h (Memecik) under CMIP6 scenarios; points are the 27-model median, bars P10–P90 of the monthly temperature anomalies. |
| `fig14_national_alternation` | Bölüm 1 veya 3 | National olive output, 1961–2025 (FAO; TÜİK final values where available). (a) Annual output. (b) Absolute year-to-year log change; its mean is 0.89 in 1990–2003, 0.21 in 2004–2021 and 0.63 in 2022–2025. |
| `fig15_forecast_vs_observed` | Bölüm 6 | Out-of-sample forecasts against observed yields, 2012–2025. Solid line: equality; dashed lines: factor of two. (a) 1 November of the previous year. (b) 1 November of the harvest year with TÜİK's second estimate. Very low yields are over-forecast at both cutoffs. |

CMIP6 verisi: World Bank Climate Change Knowledge Portal (CC BY-SA 4.0); fig13 kullanılırsa kaynak gösterilmeli.
