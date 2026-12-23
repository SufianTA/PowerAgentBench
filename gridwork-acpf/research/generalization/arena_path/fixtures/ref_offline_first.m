function mpc = ref_offline_first
% Synthetic three-bus basic AC power-flow case. Two generator rows share the reference bus.
mpc.version = '2';
mpc.baseMVA = 100;
mpc.bus = [
1 3 0 0 0 0 1 1.035 0 110 1 1.1 0.9;
2 2 8 5 0 0 1 1.055 0 110 1 1.1 0.9;
3 1 65 38 0 0 1 1 0 110 1 1.1 0.9;
];
mpc.gen = [
1 7 0 400 -400 1.035 100 0 500 -500;
1 28 0 400 -400 1.035 100 1 500 -500;
2 28 0 400 -400 1.055 100 1 500 -500;
];
mpc.branch = [
1 2 0.02 0.19 0.012 200 200 200 0 0 1 -360 360;
2 3 0.02 0.12 0.012 200 200 200 0 0 1 -360 360;
1 3 0.02 0.24 0.012 200 200 200 0 0 1 -360 360;
];
