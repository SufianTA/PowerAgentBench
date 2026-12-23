% Independently evaluate literal source files and classify availability from native matrices.
root = getenv('PGLIB_DIR');
out = getenv('NATIVE_DIR');
addpath(root);
paths = dir(fullfile(root, '*.m'));
for k = 1:numel(paths)
    [~, name] = fileparts(paths(k).name);
    try
        mpc = feval(name);
        bus_id = mpc.bus(:, 1);
        kind = mpc.bus(:, 2);
        [ok, idx] = ismember(mpc.gen(:, 1), bus_id);
        assert(all(ok) && numel(unique(bus_id)) == numel(bus_id));
        n = numel(bus_id);
        rows = (1:numel(idx))';
        on = mpc.gen(:, 8) > 0;
        total = accumarray(idx, ones(size(idx)), [n, 1]);
        available = accumarray(idx, on+0, [n, 1]);
        first = accumarray(idx, rows, [n, 1], @min, 0);
        earliest = zeros(n, 1);
        if any(on)
            earliest = accumarray(idx(on), rows(on), [n, 1], @min, 0);
        end
        % Empty groups have no source row. Octave @min can insert NaN for an empty bin.
        first(total == 0) = 0;
        earliest(available == 0) = 0;
        reg = (kind == 2) | (kind == 3);
        result = [bus_id(reg), kind(reg), total(reg), available(reg), first(reg), earliest(reg)];
        dlmwrite(fullfile(out, [name, '.tsv']), result, 'delimiter', '\t', 'precision', '%d');
    catch err
        fid = fopen(fullfile(out, [name, '.error']), 'w');
        fprintf(fid, '%s\n', err.message);
        fclose(fid);
    end
end
