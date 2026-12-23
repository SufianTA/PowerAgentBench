root = getenv('MATPOWER_DIR'); out = getenv('STUDY_DIR');
addpath(genpath(root));
names = strsplit(strtrim(fileread(fullfile(out,'names.txt'))));
for k=1:numel(names)
    name=names{k};
    if strncmp(name,'pglib_',6)
        mpc=loadcase(fullfile(getenv('PGLIB_DIR'),[name '.m']));
        save('-mat7-binary',fullfile(out,[name '.mat']),'mpc');
    else
        input=load(fullfile(out,[name '.mat'])); mpc=input.mpc;
    end
    opt=mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.enforce_q_lims',0,'pf.tol',1e-9,'pf.nr.max_it',50);
    [res,ok]=runpf(mpc,opt);
    bus=res.bus; branch=res.branch; gen=res.gen;
    save('-mat7-binary',fullfile(out,[name '-ref.mat']),'ok','bus','branch','gen');
end
