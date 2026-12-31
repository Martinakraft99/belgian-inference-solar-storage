# Solar, batteries and grid access for a Belgian AI data centre

Could an inference facility with a 96 MW peak operate on an 80 MW grid connection? This example combines a simulated European business-hours workload with Belgian solar data for 2025.

With 60 MWp of solar and a 20 MW / 50 MWh battery, the facility stays within 80 MW for **99.82% of the year**. The remaining 15.75 hours span 11 days and require another 88.9 MWh in total. A hard limit would require extra storage, another source of power or a reduction in demand during those intervals.

![Demand, solar, imports and battery charge on a September weekday](inference-day.png)

## What changes with different equipment?

| Equipment | Hours above 80 MW | Energy above 80 MW |
| --- | ---: | ---: |
| Grid only | 2,035.75 | 15,421.6 MWh |
| Solar only | 623 | 2,740.4 MWh |
| 50 MWh battery only | 509.25 | 4,024.5 MWh |
| Solar and 50 MWh battery | 15.75 | 88.9 MWh |
| Solar and 75 MWh battery | 0 | 0 MWh |

Solar produces 54.6 GWh, about 8.7% of annual consumption. With the larger battery, the model meets the 80 MW limit in every simulated quarter-hour. One year of data cannot establish year-round reliability in future years, local grid availability or how much sooner a site could connect.

![A December weekday when the battery runs out](inference-winter-day.png)

## Reproduce the results

The input files and outputs are included. From the repository root, use Python 3.11 or 3.12 in a fresh environment.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python model.py
python economics.py
```

To regenerate the figures, run `Rscript chart.R` and `Rscript days.R` with base R.

- [results.csv](results.csv) compares scenarios. **Local shift 5** is the main example. The percent column measures excess energy as a share of demand. Hours count quarter-hours over the target, multiplied by 0.25. The last two sizing measures independently vary usable storage at 80 MW or the import limit with 50 MWh.
- [dispatch.csv](dispatch.csv) contains all 35,040 intervals in Brussels time. Grid required includes any excess. Multiply MW by 0.25 to get MWh per interval.
- [weekday.csv](weekday.csv) gives mean weekday profiles for the [business-hours chart](business-hours.png).
- [economics.csv](economics.csv) compares annual costs with and without price-aware dispatch.

## Inputs and assumptions

**Demand.** [Microsoft Azure LLM Inference Trace 2024](https://github.com/Azure/AzurePublicDataset/blob/master/AzureLLMInferenceDataset2024.md), adapted under [CC BY 4.0](https://github.com/Azure/AzurePublicDataset/blob/master/LICENSE). The coding and conversational traces in code.csv and conv.csv start on 10 and 12 May 2024 UTC respectively. Each covers one week. We group generated tokens by request arrival quarter-hour, divide each series by its mean and weight them equally. See Stojkovic et al., [DynamoLLM](https://arxiv.org/abs/2408.00741).

The model repeats the weekly pattern. Each Brussels clock time takes the value five hours ahead in the UTC template, wrapping at the week boundary. This moves demand earlier by six hours in winter and seven in summer relative to the unshifted trace. A baseline and scale factor set annual demand to 629.95 GWh and peak demand to 96 MW. The 75% electrical load factor is an assumption. The traces do not measure site electricity, GPU utilisation or Belgian user activity. The model omits holidays, growth and weather-dependent cooling.

**Solar.** [Elia Open Data, ODS032](https://opendata.elia.be/explore/dataset/ods032/), Belgium, 2025, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). solar.csv contains the national production estimate and monitored capacity. We divide production by capacity and scale to 60 MWp. National figures smooth out weather variability at individual sites.

**Battery.** The battery can charge or discharge at 20 MW. Storage is measured in deliverable MWh, with 90% round-trip efficiency applied on charging. It charges when there is room under the import target, including from the grid, and discharges against excess demand. Starting and ending charge match. This strategy minimises excess energy. Other schedules can give different peak imports and hours above the limit. There is no export, degradation or backup reserve.

**Costs.** The optional calculation assumes €150/MWh from 16:00 to 21:00 Brussels time and €95/MWh otherwise. Solar costs €750/kWp over 25 years and storage €240/kWh over 12 years. Annual costs include a 7% cost of capital and 1.5% of capital expenditure for operations and maintenance. Price-aware dispatch uses foresight to shift purchases while preserving the modelled shortfalls. These illustrative prices exclude network charges, taxes, grid services and the value of earlier operation.
