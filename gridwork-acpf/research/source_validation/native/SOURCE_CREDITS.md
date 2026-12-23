# Source case credits

The upstream MATPOWER case headers below identify the seven source models, their provenance, requested citations and applicable terms. The research data archive contains the numerical matrices produced by the upstream case functions and independently produced derived solver observations. Experimental converter inputs and solved states are identified in the ledgers. See the [MATPOWER 8.1 distribution notice](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/LICENSE).

## case59

[Upstream input at the measured revision](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/data/case59.m)

```text
function mpc = case59
%CASE59 Power flow data for 59 bus Australian 14 generator system.
%   Please see CASEFORMAT for details on the case file format.
%
%   This MATPOWER file is based on reports of IEEE-PES-TR18 entitled
%   "Benchmark Systems for Small-Signal Stability Analysis and Control"
%   from IEEE PES Task Force on Benchmark Systems for Stability Controls.
%   A summary of this report has been published in the paper
%   entitled "Benchmark Models for the Analysis and Control of Small-Signal
%   Oscillatory Dynamics in Power Systems."
%
%   On below link, reports and data files for six benchmark systems have
%   been provided.
%      https://cmte.ieee.org/pes-psdp/benchmark-systems-2/
%
%   The current file is based on the Australian 14 generator system report
%   entitled "Simplified 14-Generator Model of the South East Australian
%   Power System" and its accompanying data files. In the
%   AU14GenModelData_Ver04.zip, load flow files are available for different
%   load cases. We prepared MATPOWER file based on load case 1 data, and
%   it is possible to prepare files for other load cases.
%
%   This MATPOWER file has been prepared using LF_Case01_R4_S.raw, which
%   is available in AU14GenModelData_Ver04.zip.
%
%   Notes:
%       ##bus data (LF_Case01_R4_S.raw file: BUS DATA and LOAD DATA)
%       - Bus types are based on the data file. In the data file, nineteen
%         buses 1,3,4,5,6,7,20,21,32,35,36,37,38,46,51,52,53,57, and 59 are
%         generator buses.
%       - Bus No. 1 has been considered as REF = 3. Other generator buses
%         as PV = 2. Remained buses (niether REF, nor PV) as PQ = 1.
%       - Main 14 generator buses are: 1,3,4,5,6,20,21,35,36,37,38,51,52,
%         and 53. In buses 7,32,46,57, and 59, Pg is 0.
%       - Parameters (for power flow analysis) in bus data and generator
%         data (Pd, Qd, Vm/Vg, Va, and baseKV) are based on the data file.
%       - For Gs, Bs, zone, Vmax, and Vmin, typical values of other
%         MATPOWER files were set.
%       - For area, original bus numbers' first digit, refers to the
%         corresponding area. Australian 14 generator system covers 5 areas.
%       - In this file, we converted three digit bus numbers to 1-59 buses.
%         Also, we consider whole system as a single area, so we set all
%         areas as 1 (1 ref bus; 1 area).
%       ##generator data (LF_Case01_R4_S.raw file: GENERATOR DATA)
%       - For Pg and Qg, the data file values were set.
%       - For Qmin and Qmax, no limits were set (-Inf,Inf).
%       - For Pmin and Pmax, (0, Inf) were considered.
%       - For mBase, status, Pmax, Pmin, Pc1, Pc2, Qc1min, Qc1max, Qc2min,
%         Qc2max, ramp_agc, ramp_10, ramp_30, ramp_q, and apf, MATPOWER
%         typical values were set.
%       ##branch data (LF_Case01_R4_S.raw file: BRANCH DATA and TRANSFORMER
%         DATA)
%       - For transmission lines, r, x, and b values from BRANCH DATA and
%         ratio = 1 were entered.
%       - For transmission line (29-30), x value was -0.03370, which was
%         set positive.
%       - For transformers, x and ratio values from TRANSFORMER DATA were used.
%       - For rateA, rateB, and rateC, 0 was set (MATPOWER Manual: set to 0
%         for unlimited).
%       - For angle, status, angmin, and angmax, typical MATPOWER values
%         were set.
%       - Bus numbers from LF_Case01_R4_S.raw file were changed as follows:
%
%           101  >  1     ref
%           102     2
%           201     3     PV
%           202     4     PV
%           203     5     PV
%           204     6     PV
%           205     7     PV
%           206     8
%           207     9
%           208     10
%           209     11
%           210     12
%           211     13
%           212     14
%           213     15
%           214     16
%           215     17
%           216     18
%           217     19
%           301     20     PV
%           302     21     PV
%           303     22
%           304     23
%           305     24
%           306     25
%           307     26
%           308     27
%           309     28
%           310     29
%           311     30
%           312     31
%           313     32     PV
%           314     33
%           315     34
%           401     35     PV
%           402     36     PV
%           403     37     PV
%           404     38     PV
%           405     39
%           406     40
%           407     41
%           408     42
%           409     43
%           410     44
%           411     45
%           412     46     PV
%           413     47
%           414     48
%           415     49
%           416     50
%           501     51     PV
%           502     52     PV
%           503     53     PV
%           504     54
%           505     55
%           506     56
%           507     57     PV
%           508     58
%           509  >  59     PV
%
%   References:
%       [1] C. Canizares et al., "Benchmark Models for the Analysis and
%           Control of Small-Signal Oscillatory Dynamics in Power Systems,"
%           in IEEE Transactions on Power Systems, vol. 32, no. 1,
%           pp. 715-722, Jan. 2017,
%           doi: 10.1109/TPWRS.2016.2561263.
%       [2] Benchmark Systems for Small-Signal Stability Analysis and Control.
%           https://cmte.ieee.org/pes-psdp/benchmark-systems-2/
%       [3] M.J. Gibbard & D.J. Vowles, "Simplified 14-Generator Model of
%           the South East Australian Power System", Revision 4, School
%           of Electrical & Electronic Engineering, The University of
%           Adelaide, South Australia, 14 June 2014.
%           (references [3] as source of data)

%   MATPOWER
%   Licensed under the Creative Commons Attribution 4.0 International license,
%   https://creativecommons.org/licenses/by/4.0/

%% MATPOWER Case Format : Version 2
```

## case1888rte

[Upstream input at the measured revision](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/data/case1888rte.m)

```text
function mpc = case1888rte
%CASE1888RTE  AC Power flow data for French system.
%   Please see CASEFORMAT for details on the case file format.
%
%   This case accurately represents the size and complexity of French
%   very high voltage transmission network.
%   Part of this data was sampled in the offline platform of iTesla project.
%   These data can be used to validate mathematical methods and tools.
%   These data should NOT be used for operation
%   nor planning of the French or European grids.
%
%   When publishing results based on this data, please cite:
%
%     C. Josz, S. Fliscounakis, J. Maeght, and P. Panciatici, "AC Power Flow
%     Data in MATPOWER and QCQP Format: iTesla, RTE Snapshots, and PEGASE"
%     https://arxiv.org/abs/1603.01533
%
%   Contacts:
%     Cedric Josz, Stephane Fliscounakis, Jean Maeght, Patrick Panciatici
%     Primary contact for this file: Jean Maeght
%     firstname.lastname@rte-france.com
%     Reseau de Transport d'Electricite (French Transmission System Operator)
%     R&D Division, Paris La Defense
%
%   Modifications:
%     v2 - 2019-06-05 - Generator has been added at slack bus.
%
%   June 5th, 2019

%   MATPOWER
%   Copyright (c) 2016, 2019 by Cedric Josz, Stephane Fliscounakis, Jean Maeght,
%   and Patrick Panciatici
%   Licensed under the Creative Commons Attribution 4.0 International license,
%   https://creativecommons.org/licenses/by/4.0/

%% MATPOWER Case Format : Version 2
```

## case39

[Upstream input at the measured revision](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/data/case39.m)

```text
function mpc = case39
%CASE39 Power flow data for 39 bus New England system.
%   Please see CASEFORMAT for details on the case file format.
%
%   Data taken from [1] with the following modifications/additions:
%
%       - renumbered gen buses consecutively (as in [2] and [4])
%       - added Pmin = 0 for all gens
%       - added Qmin, Qmax for gens at 31 & 39 (copied from gen at 35)
%       - added Vg based on V in bus data (missing for bus 39)
%       - added Vg, Pg, Pd, Qd at bus 39 from [2] (same in [4])
%       - added Pmax at bus 39: Pmax = Pg + 100
%       - added line flow limits and area data from [4]
%       - added voltage limits, Vmax = 1.06, Vmin = 0.94
%       - added identical quadratic generator costs
%       - increased Pmax for gen at bus 34 from 308 to 508
%         (assumed typo in [1], makes initial solved case feasible)
%       - re-solved power flow
% 
%   Notes:
%       - Bus 39, its generator and 2 connecting lines were added
%         (by authors of [1]) to represent the interconnection with
%         the rest of the eastern interconnect, and did not include
%         Vg, Pg, Qg, Pd, Qd, Pmin, Pmax, Qmin or Qmax.
%       - As the swing bus, bus 31 did not include and Q limits.
%       - The voltages, etc in [1] appear to be quite close to the
%         power flow solution of the case before adding bus 39 with
%         it's generator and connecting branches, though the solution
%         is not exact.
%       - Explicit voltage setpoints for gen buses are not given, so
%         they are taken from the bus data, however this results in two
%         binding Q limits at buses 34 & 37, so the corresponding
%         voltages have probably deviated from their original setpoints.
%       - The generator locations and types are as follows:
%           1   30      hydro
%           2   31      nuke01
%           3   32      nuke02
%           4   33      fossil02
%           5   34      fossil01
%           6   35      nuke03
%           7   36      fossil04
%           8   37      nuke04
%           9   38      nuke05
%           10  39      interconnection to rest of US/Canada
%
%   This is a solved power flow case, but it includes the following
%   violations:
%       - Pmax violated at bus 31: Pg = 677.87, Pmax = 646
%       - Qmin violated at bus 37: Qg = -1.37,  Qmin = 0
%
%   References:
%   [1] G. W. Bills, et.al., "On-Line Stability Analysis Study"
%       RP90-1 Report for the Edison Electric Institute, October 12, 1970,
%       pp. 1-20 - 1-35.
%       prepared by E. M. Gulachenski - New England Electric System
%                   J. M. Undrill     - General Electric Co.
%       "generally representative of the New England 345 KV system, but is
%        not an exact or complete model of any past, present or projected
%        configuration of the actual New England 345 KV system.
%   [2] M. A. Pai, Energy Function Analysis for Power System Stability,
%       Kluwer Academic Publishers, Boston, 1989.
%       (references [3] as source of data)
%   [3] Athay, T.; Podmore, R.; Virmani, S., "A Practical Method for the
%       Direct Analysis of Transient Stability," IEEE Transactions on Power
%       Apparatus and Systems , vol.PAS-98, no.2, pp.573-584, March 1979.
%       URL: https://doi.org/10.1109/TPAS.1979.319407
%       (references [1] as source of data)
%   [4] Data included with TC Calculator at http://www.pserc.cornell.edu/tcc/
%       for 39-bus system.

%   MATPOWER

%% MATPOWER Case Format : Version 2
```

## case118

[Upstream input at the measured revision](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/data/case118.m)

```text
function mpc = case118
%CASE118    Power flow data for IEEE 118 bus test case.
%   Please see CASEFORMAT for details on the case file format.
%   This data was converted from IEEE Common Data Format
%   (ieee118cdf.txt) on 15-Oct-2014 by cdf2matp, rev. 2393
%   See end of file for warnings generated during conversion.
%
%   Converted from IEEE CDF file from:
%       https://labs.ece.uw.edu/pstca/
%   With baseKV data take from the PSAP format file from the same site,
%   added manually on 10-Mar-2006.
%   Branches 86--87, 68--116 changed from transmission lines (tap ratio = 0)
%   to transformers (tap ratio = 1) for consistency with bus base voltages
%   on 2019-02-15.
% 
%   08/25/93 UW ARCHIVE           100.0  1961 W IEEE 118 Bus Test Case

%   MATPOWER

%% MATPOWER Case Format : Version 2
```

## case118zh

[Upstream input at the measured revision](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/data/case118zh.m)

```text
function mpc = case118zh
%CASE118ZH  Power flow data for 118 bus distribution system from Zhang, et al
%   Please see CASEFORMAT for details on the case file format.
%
%   Data from ...
%       Zhang D, Fu Z, Zhang L (2007) An improved TS algorithm for
%       loss-minimum reconfiguration in large-scale distribution systems.
%       77:685-694. doi: 10.1016/j.epsr.2006.06.005
%       URL: https://doi.org/10.1016/j.epsr.2006.06.005

%% MATPOWER Case Format : Version 2
```

## case_ACTIVSg200

[Upstream input at the measured revision](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/data/case_ACTIVSg200.m)

```text
function mpc = case_ACTIVSg200
%CASE_ACTIVSG200  Synthetic Illinois 200-bus power system model.
%
%   This is an entirely synthetic 200 bus case, geographically situated
%   in the central part of the US state of Illinois. The case is
%   designed with a 230 and 115 kV transmission network to serve
%   a load that roughly mimics the actual population of its geographic
%   footprint. The synthetic transmission system was designed by
%   algorithms described in [1] to be statistically similar to actual
%   transmission system models but without modeling any actual lines.
%
%   When publishing results based on this data, please cite:
%
%   [1] A.B. Birchfield, T. Xu, K.M. Gegner, K.S. Shetye, T.J. Overbye,
%       "Grid Structural Characteristics as Validation Criteria for
%       Synthetic Networks," IEEE Transactions on Power Systems,
%       vol. 32, no. 4, pp. 3258-3265, July 2017.
%       doi: 10.1109/TPWRS.2016.2616385
%
%   This is a synthetic power system model that does not represent the
%   actual grid. It was developed as part of the US ARPA-E GRID DATA
%   research project and contains no CEII.
%
%   One-line diagrams and other data formats available at:
%       https://electricgrids.engr.tamu.edu
%
%   May 16, 2017

%   Created from ACTIV_SG_200.pwb, saved by
%   PowerWorld Simulator, version 20 Beta, build date May 19, 2017,
%   then by MATPOWER 6.

%   MATPOWER
%   Copyright (c) 2017 by A.B. Birchfield, T. Xu, K.M. Gegner, K.S. Shetye,
%   and T.J. Overbye
%   Licensed under the Creative Commons Attribution 4.0 International license,
%   https://creativecommons.org/licenses/by/4.0/

%% MATPOWER Case Format : Version 2
```
