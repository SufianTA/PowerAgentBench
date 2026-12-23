% Trace the native reference transition with printed IDs mapped back to source bus labels.
addpath(genpath(getenv('MATPOWER_ROOT')));
c = case2848rte();
internal = ext2int(c);
base = mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.tol',1e-8,'pf.nr.max_it',50);
[free, ok] = runpf(c,base); assert(ok);
initial_refs = c.bus(c.bus(:,2)==3,1);
for mode = 1:2
    test = c;
    source_refs = ismember(c.gen(:,1),initial_refs) & c.gen(:,8)>0;
    if mode == 2, test.gen(source_refs,4)=1e7; test.gen(source_refs,5)=-1e7; end
    options = mpoption(base,'verbose',1,'pf.enforce_q_lims',2);
    trace = evalc('[sol,ok]=runpf(test,options);');
    assert(ok);
    ids = regexp(trace,'Bus ([0-9]+) is new slack bus','tokens');
    raw = zeros(1,numel(ids));
    for k=1:numel(ids), raw(k)=str2double(ids{k}{1}); end
    source = internal.order.bus.i2e(raw);
    final_refs = sol.bus(sol.bus(:,2)==3,1);
    if ~isempty(source), assert(source(end)==final_refs(end)); end
    tracked = unique([initial_refs;source(:);19]);
    rec = cell(numel(tracked),1);
    for k=1:numel(tracked)
        n=tracked(k); in=c.gen(:,1)==n & c.gen(:,8)>0; ix=sol.bus(:,1)==n;
        rec{k}=struct('source_bus',n,'initial_type',c.bus(ix,2),'final_type',sol.bus(ix,2), ...
           'source_p_mw',sum(c.gen(in,2)),'solved_p_mw',sum(sol.gen(in,2)), ...
           'unlimited_q_mvar',sum(free.gen(in,3)),'solved_q_mvar',sum(sol.gen(in,3)), ...
           'input_qmax_mvar',sum(test.gen(in,4)),'input_qmin_mvar',sum(test.gen(in,5)));
    end
    item=struct('widen_only_original_reference',logical(mode==2),'tracked_buses',{rec}, ...
                'new_refs_internal',{num2cell(raw)},'new_refs_source',{num2cell(source(:)')}, ...
                'initial_refs_source',{num2cell(initial_refs(:)')},'final_refs_source',{num2cell(final_refs(:)')});
    fprintf('NATIVE_REFERENCE %s\n',jsonencode(item));
end
