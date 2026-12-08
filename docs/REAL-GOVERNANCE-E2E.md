# Real Governance E2E (Chapter 23)

Command:

```bash
cd ~/Veltrix-Forge
python3 -B -m unittest tests.test_forge_constitutio_e2e -v
```

Isolation tempdirs only. Four identities: alice, bob, cara, dana. Two+ forums.

## Gates (22/22)

1. Founder forum create  
2. Joint forum create  
3. Independent constitutions  
4. Mode permission differences  
5. Legal proposal  
6. Unauthorized proposal denied  
7. Real votes  
8. Duplicate vote denied  
9. Quorum shortfall  
10. Proposal passes  
11. Failed resolution not executable  
12. Resolution executed (real side-effect)  
13. Duplicate execute denied  
14. Delegation granted  
15. Delegation revoked / inactive  
16. Charter revision  
17. Mode transition  
18. No cross-forum decrypt  
19. Cross-forum governance denied  
20. Cold restart restores history/auth  
21. Revoked principal still denied  
22. Execution state consistent after failed re-exec  

Evidence log: `evidence/phase2-constitutio-e2e.log`
