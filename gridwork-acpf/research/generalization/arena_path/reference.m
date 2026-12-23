addpath(genpath(getenv('MATPOWER_ROOT')));
out=getenv('ARENA_TRIAL_OUT');
items=dir(fullfile(out,'*.m'));
for j=1:numel(items)
    [~, name]=fileparts(items(j).name);
    mpc=loadcase(fullfile(out,items(j).name));
    opt=mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.enforce_q_lims',0,'pf.tol',1e-9,'pf.nr.max_it',50);
    [result, ok]=runpf(mpc,opt);
    original_bus=mpc.bus;
    original_gen=mpc.gen;
    original_branch=mpc.branch;
    bus=result.bus;
    branch=result.branch;
    save('-mat7-binary',fullfile(out,[name '-native.mat']),'ok','bus','branch','original_gen','original_bus','original_branch');
end
