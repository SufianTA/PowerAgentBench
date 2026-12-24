    #[test]
    fn asymmetric_source_ends_and_legacy_sidecar() {
        let mut net = test_net(vec![test_bus(1, BusType::Ref), test_bus(2, BusType::Pq)]);
        net.buses_mut()[0].base_kv = 138.0;
        net.buses_mut()[1].base_kv = 230.0;
        net.shunts_mut().push(Shunt::new(BusId(1), 0.0, 2.5));
        for (uid, from, to, b_fr, b_to) in [
            ("from-only", 1, 2, 0.04, 0.0),
            ("to-only", 2, 1, 0.0, 0.08),
            ("no-charging", 1, 2, 0.0, 0.0),
        ] {
            let mut tx = test_branch(from, to, 1.0);
            tx.uid = Some(uid.to_owned());
            tx.charging = Some(BranchCharging { g_fr: 0.0, b_fr, g_to: 0.0, b_to });
            net.branches_mut().push(tx);
        }
        let out = write_pandapower_json(&net);
        let shunts = written_frame(&out.text, "shunt");
        assert_eq!(col(&shunts, "bus"), vec![json!(0), json!(0), json!(0)]);
        assert_eq!(col(&shunts, "q_mvar"), vec![json!(-2.5), json!(-4.0), json!(-8.0)]);
        let map = element_map::finish(out.element_map, &mut Vec::new()).unwrap().unwrap();
        if let Ok(dir) = std::env::var("POWERIO_WITNESS") {
            let dir = std::path::PathBuf::from(dir);
            std::fs::write(dir.join("native.json"), out.text).unwrap();
            std::fs::write(dir.join("sidecar.json"), map.to_json()).unwrap();
        }
        let sidecar: Value = serde_json::from_str(&map.to_json()).unwrap();
        for (uid, key, index) in [("from-only", "from", 1), ("to-only", "to", 2)] {
            let ends = sidecar["branch"][uid]["terminal_charging"].as_object().unwrap();
            assert_eq!(ends.len(), 1);
            assert_eq!(ends[key], json!({"table": "shunt", "index": index, "key": index.to_string()}));
        }
        assert!(sidecar["branch"]["no-charging"].get("terminal_charging").is_none());
    }

