% Evaluate complete upstream MATPOWER case functions with GNU Octave.
% Usage: CASE_NAMES='case14,case39' MATPOWER_ROOT=/path/to/matpower ...
%        CASE_OUT=/path/to/out octave-cli --quiet export_cases.m
root = getenv('MATPOWER_ROOT');
destination = getenv('CASE_OUT');
names = strsplit(getenv('CASE_NAMES'), ',');
assert(!isempty(root) && !isempty(destination));
addpath(fullfile(root, 'lib'));
addpath(fullfile(root, 'data'));
mkdir(destination);
for i = 1:length(names)
    name = names{i};
    assert(!isempty(regexp(name, '^case[A-Za-z0-9_]+$', 'once')));
    mpc = feval(name);
    assert(strcmp(mpc.version, '2'));
    out = struct('version', '2', 'baseMVA', mpc.baseMVA, ...
                 'bus', mpc.bus(:,1:13), 'gen', mpc.gen(:,1:10), 'branch', mpc.branch(:,1:13));
    path = fullfile(destination, [name '.json']);
    fid = fopen(path, 'w');
    assert(fid >= 0);
    fputs(fid, jsonencode(out));
    fclose(fid);
end
