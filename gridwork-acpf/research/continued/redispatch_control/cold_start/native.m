root=getenv('MATPOWER_DIR'); out=getenv('STUDY_DIR');
addpath(genpath(root)); addpath(fileparts(mfilename('fullpath')));
for rev=[0,1]
    if rev, name='rts73_redispatched_reverse'; else, name='rts73_redispatched'; end
    orig=loadcase(fullfile(out,[name '.m']));
    rows101=find(orig.gen(:,1)==101); assert(numel(rows101)==4);
    order=(1:size(orig.gen,1))'; if rev, order(rows101)=flipud(order(rows101)); end
    for cold=[0,1]
        mpc=orig;
        if cold
            mpc.bus(:,8)=1; mpc.bus(:,9)=0;
            for k=find(ismember(mpc.bus(:,2),[2,3]))'
                vg=unique(mpc.gen(mpc.gen(:,1)==mpc.bus(k,1) & mpc.gen(:,8)>0,6));
                assert(numel(vg)==1); mpc.bus(k,8)=vg;
            end
        end
        assert(isequal(rmfield(orig,'bus'),rmfield(mpc,'bus')));
        assert(isequal(orig.bus(:,[1:7,10:end]),mpc.bus(:,[1:7,10:end])));
        save('-mat7-binary',fullfile(out,sprintf('in-%d-%d.mat',cold,rev)),'mpc','order');
        for lim=[0,1]
            stem=fullfile(out,sprintf('mp-%d-%d-%d',cold,rev,lim));
            setenv('RTS_INIT_TRACE',stem);
            opt=mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.enforce_q_lims',lim,'pf.tol',1e-10,'pf.nr.max_it',50);
            rec=struct('status','unavailable');
            try
                [r,success]=runpf(mpc,opt);
                rec.iterations=r.iterations;
                i2e=r.order.bus.i2e;
                assert(isequal(r.bus(:,1),mpc.bus(:,1)) && isequal(r.gen(:,[1,8]),mpc.gen(:,[1,8])));
                assert(isequal(r.branch(:,1:2),mpc.branch(:,1:2)));
                r=struct('bus',r.bus(:,1:13),'branch',r.branch(:,1:17),'gen',r.gen(:,1:10));
                save('-mat7-binary',[stem '.mat'],'r','i2e','order');
                if success, rec.status='assessed'; else, rec.reason='runpf returned unsuccessful'; end
            catch err
                rec.reason=err.message;
            end
            fid=fopen([stem '.json'],'w');fprintf(fid,'%s\n',jsonencode(rec));fclose(fid);
        end
    end
end
