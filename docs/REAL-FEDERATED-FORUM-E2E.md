# Real Federated Forum E2E (Chapter 22)

```bash
cd ~/Veltrix-Forge
python3 -B -m unittest tests.test_forge_foederatio_e2e -v
```

25/25 PASS on **two local ForumEngine nodes + real TreatyEngine HTTP**.
`federated_network_claim=false`. `cross_node_qemu_wan=BLOCKED`.
Evidence: `evidence/phase3-foederatio-e2e.*`
