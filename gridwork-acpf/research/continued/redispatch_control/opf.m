root=getenv('MATPOWER_DIR'); data=getenv('PGLIB_DIR'); out=getenv('STUDY_DIR');
addpath(genpath(root));
mpc=loadcase(fullfile(data,'pglib_opf_case73_ieee_rts.m'));
save('-mat7-binary',fullfile(out,'source.mat'),'mpc');
options=mpoption('verbose',0,'out.all',0,'model','AC','opf.ac.solver','MIPS','opf.flow_lim','S',...
    'opf.violation',1e-7,'mips.feastol',1e-9,'mips.gradtol',1e-7,'mips.comptol',1e-7,...
    'mips.costtol',1e-7,'mips.max_it',200);
rec=struct('solver','MATPOWER 8.1 MIPS AC OPF','success',false);
try
    [r,ok]=runopf(mpc,options);
    rec.success=logical(ok);
    rec.objective=r.f;
    if ok
        bus=r.bus(:,1:13); gen=r.gen(:,1:10); branch=r.branch(:,1:17);
        save('-mat7-binary',fullfile(out,'witness.mat'),'bus','gen','branch');
    else
        rec.reason='Native OPF returned unsuccessful';
    end
catch err
    rec.reason=err.message;
end
fid=fopen(fullfile(out,'opf-status.json'),'w');fprintf(fid,'%s\n',jsonencode(rec));fclose(fid);
