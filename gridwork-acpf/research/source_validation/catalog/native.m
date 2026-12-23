% Execute only pinned stock MATPOWER data functions from the checked-out tree.
% Temporary row-major IEEE doubles are read by study.py and never published.
function native()
    mp = getenv('CATALOG_MATPOWER');
    tmp = getenv('CATALOG_SCRATCH');
    addpath(mp);
    install_matpower(1, 0, 0);
    names = strsplit(strtrim(fileread(fullfile(tmp, 'cases.txt'))), "\n");
    selected = strsplit(strtrim(fileread(fullfile(tmp, 'selected.txt'))), "\n");
    opts = mpoption('verbose', 0, 'out.all', 0, 'pf.enforce_q_lims', 0);
    for i = 1:numel(names)
        name = strtrim(names{i});
        info = struct('octave', version(), 'loaded', false);
        try
            m = loadcase(fullfile(mp, 'data', [name '.m']));
            info.loaded = true;
            info.fields = sort(fieldnames(m));
            info.version = m.version;
            for key = {'baseMVA', 'bus', 'gen', 'branch'}
                k = key{1};
                info.sizes.(k) = size(m.(k));
                write_doubles(fullfile(tmp, [name '.' k]), m.(k));
            end
        catch err
            if info.loaded, rethrow(err); end
            info.load_error = err.message;
        end
        if info.loaded && any(strcmp(name, selected))
            try
                [r, ok] = runpf(m, opts);
                info.pf_converged = logical(ok);
                if ok
                    for key = {'bus', 'gen', 'branch'}
                        k = key{1};
                        info.pf_sizes.(k) = size(r.(k));
                        write_doubles(fullfile(tmp, [name '.sol.' k]), r.(k));
                    end
                end
            catch err
                info.pf_error = err.message;
            end
        end
        fid = fopen(fullfile(tmp, [name '.json']), 'w');
        assert(fid >= 0);
        fprintf(fid, '%s', jsonencode(info));
        assert(fclose(fid) == 0);
        clear m r
    end
end

function write_doubles(path, data)
    fid = fopen(path, 'wb', 'ieee-le');
    assert(fid >= 0);
    assert(fwrite(fid, data.', 'double') == numel(data));
    assert(fclose(fid) == 0);
end
