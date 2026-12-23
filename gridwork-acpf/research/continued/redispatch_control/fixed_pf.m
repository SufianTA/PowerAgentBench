root=getenv('MATPOWER_DIR'); out=getenv('STUDY_DIR'); addpath(genpath(root));
load(fullfile(out,'source.mat')); original=mpc; clear mpc
if ~exist(fullfile(out,'rts73_redispatched.m'),'file'), return; end
witness=load(fullfile(out,'witness.mat'));
rows101=find(original.gen(:,1)==101); assert(numel(rows101)==4);
for rev=[0,1]
    if rev, name='rts73_redispatched_reverse'; else, name='rts73_redispatched'; end
    mpc=loadcase(fullfile(out,[name '.m']));
    order=(1:size(original.gen,1))';
    if rev, order(rows101)=flipud(order(rows101)); end
    expected=original; expected.bus(:,8:9)=witness.bus(:,8:9);
    on=find(expected.gen(:,8)>0);
    [located,buspos]=ismember(expected.gen(on,1),original.bus(:,1)); assert(all(located));
    expected.gen(on,2:3)=witness.gen(on,2:3); expected.gen(on,6)=witness.bus(buspos,8);
    assert(isequal(mpc.bus,expected.bus) && isequal(mpc.gen,expected.gen(order,:)) && isequal(mpc.branch,original.branch));
    assert(isequal(mpc.areas,original.areas) && isequal(mpc.gencost,original.gencost(order,:)));
    save('-mat7-binary',fullfile(out,sprintf('input-%d.mat',rev)),'mpc','order');
    for lim=[0,1]
        opt=mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.enforce_q_lims',lim,'pf.tol',1e-10,'pf.nr.max_it',50);
        rec=struct('status','unavailable');
        try
            [r,ok]=runpf(mpc,opt);
            if ok
                assert(isequal(mpc.bus(:,1),r.bus(:,1)) && isequal(mpc.branch(:,1:2),r.branch(:,1:2)));
                assert(isequal(mpc.gen(:,[1,8]),r.gen(:,[1,8])));
                r=struct('bus',r.bus(:,1:13),'branch',r.branch(:,1:17),'gen',r.gen(:,1:10));
                save('-mat7-binary',fullfile(out,sprintf('pf-%d-%d.mat',rev,lim)),'r','order');
                rec.status='assessed';
            else
                rec.reason='Native PF returned unsuccessful';
            end
        catch err
            rec.reason=err.message;
        end
        fid=fopen(fullfile(out,sprintf('pf-%d-%d.json',rev,lim)),'w');
        fprintf(fid,'%s\n',jsonencode(rec));fclose(fid);
    end
end
