# CHIMERA Scientific Provenance and Research Ethics

**Purpose**: Establish ethical guidelines, scientific integrity standards, and provenance requirements for CHIMERA research.  
**Scope**: All research outputs, publications, documentation, and claims.  
**Status**: Active  

---

## 1. Core Ethical Principles

### 1.1 Research Integrity
- **Honesty**: Report results truthfully without fabrication or falsification
- **Transparency**: Document methods, limitations, and assumptions clearly
- **Reproducibility**: Provide sufficient detail for independent replication
- **Attribution**: Credit all contributors and prior work appropriately

### 1.2 Responsible AI Development
- **Simulation-Only**: CHIMERA is strictly a simulation research platform
- **No Weaponization**: Never develop or assist in developing autonomous weapons
- **Safety Focus**: Emphasize obstacle avoidance and resilient flight for civilian applications
- **Honest Capabilities**: Do not overstate system capabilities or intelligence

---

## 2. Scope and Limitations

### 2.1 What CHIMERA Is
- A **simulation-only** research platform for studying bio-inspired flight control
- An implementation of **fruit-fly visual neural subsystems** (specific, limited biology)
- A **quadcopter physics simulator** using PyBullet rigid-body dynamics
- A **testbed for obstacle avoidance** and navigation algorithms
- An **open research tool** for academic and civilian applications

### 2.2 What CHIMERA Is NOT
- ❌ **Not a full brain emulation** (only visual processing subsystem)
- ❌ **Not autonomous real-world flight** (simulation only)
- ❌ **Not general artificial intelligence** (narrow task-specific system)
- ❌ **Not validated against real drones** (no physical flight data)
- ❌ **Not a weapon system** or dual-use military application

### 2.3 Required Disclaimers

**All publications, presentations, and documentation must include**:

> "CHIMERA is a simulation-only research platform. Results are generated in PyBullet physics simulation and have not been validated against real-world flight data. The system implements specific fruit-fly visual processing pathways, not a complete brain emulation."

---

## 3. Data Provenance

### 3.1 Simulation Data
- **All experimental results are simulation-generated**
- **No fabricated data**: Never manually edit telemetry or invent results
- **No extrapolation**: Don't claim simulated results apply to real drones without validation
- **Version tracking**: Record exact software versions for all experiments

### 3.2 Required Metadata

Every experiment result must include:
```json
{
  "experiment_id": "unique-identifier",
  "timestamp": "ISO-8601-datetime",
  "software_version": {
    "chimera": "git-commit-hash",
    "gym_pybullet_drones": "git-commit-hash-or-version",
    "pybullet": "version-number",
    "python": "3.12.x"
  },
  "hardware": {
    "platform": "linux/darwin/windows",
    "architecture": "x86_64/arm64"
  },
  "config": {
    "scenario": "scenario-name",
    "controller": "controller-name",
    "random_seed": 42,
    "physics_hz": 240,
    "control_hz": 48
  }
}
```

### 3.3 Reproducibility Requirements
- **Deterministic seeds**: All experiments must use explicit random seeds
- **Version pins**: Lock dependency versions in `requirements.txt`
- **Platform documentation**: Document known platform-specific behaviors
- **Floating-point tolerance**: Accept small differences across platforms (document threshold)

---

## 4. Attribution and Licensing

### 4.1 Third-Party Dependencies

**gym-pybullet-drones**:
- **License**: MIT
- **Authors**: Jacopo Panerati and contributors
- **Usage**: Physics environment, PID controller, drone model
- **Citation**: Required in all publications using CHIMERA
- **Attribution**: Must include in THIRD_PARTY.md

**PyBullet**:
- **License**: zlib
- **Project**: Bullet Physics (Erwin Coumans et al.)
- **Usage**: Rigid-body dynamics, collision detection
- **Citation**: Required in publications

**Biological Inspiration**:
- If implementing specific papers on fruit fly vision, cite original research
- Document which neural pathways are modeled vs. simplified
- Don't claim biological realism without neuroscience validation

### 4.2 CHIMERA Licensing
- **License**: MIT (permissive, attribution required)
- **Commercial use**: Allowed with attribution
- **Modifications**: Allowed, must retain license and copyright notices
- **No warranty**: Software provided "as-is"

### 4.3 Citation Format

**For Publications**:
```
@software{chimera2026,
  author = {CHIMERA Contributors},
  title = {CHIMERA: Bio-Inspired Neural Flight Simulation},
  year = {2026},
  url = {https://github.com/[repo-url]},
  note = {Simulation-only research platform}
}

@software{gym-pybullet-drones,
  author = {Panerati, Jacopo and others},
  title = {gym-pybullet-drones},
  year = {2020},
  url = {https://github.com/learnsyslab/gym-pybullet-drones}
}
```

---

## 5. Research Ethics

### 5.1 Dual-Use Considerations

**CHIMERA has potential dual-use applications. We prohibit**:
- Development of autonomous weapon systems
- Surveillance systems targeting individuals without consent
- Applications causing harm to humans or property
- Military applications without ethical oversight

**Acceptable uses**:
- Search and rescue operations
- Environmental monitoring
- Package delivery (civilian)
- Agricultural applications
- Entertainment and education
- Academic research

### 5.2 Safety and Testing

**Before any real-world application**:
1. Extensive simulation validation
2. Independent code review
3. Safety-critical testing protocols
4. Regulatory compliance verification
5. Human oversight requirements

**We do not claim readiness for real-world deployment**

### 5.3 Privacy and Data
- No collection of personal data
- No identifiable information in telemetry
- No transmission of data to external servers
- Local execution only

---

## 6. Scientific Standards

### 6.1 Experimental Rigor

**Required practices**:
- Pre-register hypotheses before experiments (when applicable)
- Report all experiments, not just successful ones
- Document negative results
- Use appropriate statistical methods
- Report confidence intervals and error margins
- Avoid p-hacking and cherry-picking results

**Forbidden practices**:
- HARKing (Hypothesizing After Results are Known)
- Selective reporting of favorable results
- Manipulating data to achieve desired outcomes
- Claiming statistical significance without proper tests

### 6.2 Replication and Validation

**Replication package must include**:
- Complete source code (version-controlled)
- Exact dependency versions
- Random seeds for all experiments
- Configuration files
- Analysis scripts
- README with step-by-step instructions

**Validation requirements**:
- Independent replication by another researcher
- Sensitivity analysis on key parameters
- Comparison with baseline methods
- Discussion of limitations

### 6.3 Peer Review and Publication

**Before publication**:
- Internal review by team members
- External review when possible
- Verification of all claims
- Ethics checklist completion
- Reproducibility package testing

**Open science**:
- Prefer open-access venues
- Share code and data when possible
- Engage with community feedback

---

## 7. Bio-Inspired Claims

### 7.1 Accurate Biological Attribution

**When implementing fruit fly visual processing**:
- Cite specific neuroscience papers
- Document which aspects are biologically inspired vs. engineered
- Don't claim biological realism without validation
- Acknowledge simplifications and abstractions

**Example accurate claim**:
> "Our obstacle avoidance system is inspired by optic flow processing in the fruit fly lobula plate, specifically the motion-sensitive neurons described in [Citation]. We implement a simplified version that captures the directional selectivity while omitting the full neural complexity."

**Example inaccurate claim** (avoid):
> "Our system replicates the complete visual system of the fruit fly brain."

### 7.2 Neural Network Terminology

**Acceptable**:
- "Bio-inspired neural network"
- "Simplified model of fruit fly visual neurons"
- "Computational model inspired by insect vision"

**Avoid**:
- "Artificial fruit fly brain"
- "Complete neural emulation"
- "Digital insect consciousness"

---

## 8. Reporting Results

### 8.1 Required Disclosures

**Every publication must disclose**:
- Simulation-only nature of experiments
- Physics engine and version
- Known limitations and simplifications
- Validation status against real flight data (none, typically)
- Funding sources (if applicable)
- Conflicts of interest (if any)

### 8.2 Statistical Reporting

**Required for quantitative claims**:
- Sample size (number of experiments)
- Random seed range or specific seeds used
- Mean and standard deviation
- Confidence intervals (typically 95%)
- Statistical tests used (t-test, ANOVA, etc.)
- Effect sizes

**Example**:
> "Position error at hover: 0.08 ± 0.02 m (mean ± SD, n=50 trials, seeds 0-49). The PID controller significantly outperformed the baseline (t(98)=5.2, p<0.001, Cohen's d=1.04)."

### 8.3 Visualizations

**Honest visualization practices**:
- Don't truncate axes to exaggerate effects
- Include error bars
- Show raw data points when feasible
- Label axes clearly
- Use colorblind-friendly palettes
- Provide figure legends

---

## 9. Version Control and Provenance

### 9.1 Git Practices

**Commit messages should include**:
- What changed (code, experiments, docs)
- Why the change was made
- Reference to issue or paper section if applicable

**Tags for releases**:
```bash
git tag -a v1.0-icra2027 -m "Code for ICRA 2027 submission"
```

### 9.2 Experiment Logging

**Every experiment run saves**:
- Full configuration (JSON)
- Git commit hash
- Timestamp (ISO-8601)
- Hardware platform
- Results and telemetry

**Archival**:
- Keep experiment results for at least 5 years
- Back up to multiple locations
- Document storage location in paper supplementary material

---

## 10. Collaboration and Credit

### 10.1 Authorship

**Criteria for authorship** (follow CRediT taxonomy):
- Substantial contributions to conception, design, or implementation
- Drafting or critical revision of manuscript
- Approval of final version
- Accountability for accuracy and integrity

**Non-authorship contributions**:
- Acknowledge in paper acknowledgments section
- Include in software contributors list
- Credit in code comments for specific contributions

### 10.2 AI Assistance Disclosure

**For work involving AI coding assistants (like this session)**:
- Disclose AI tool usage in methods or acknowledgments
- Human researchers retain full responsibility for correctness
- Review and validate all AI-generated code
- Do not claim AI-generated content as solely human work

**Example acknowledgment**:
> "Code development was assisted by Kiro AI (Anthropic). All code was reviewed, tested, and validated by human researchers."

---

## 11. Incident Response

### 11.1 If Errors Are Discovered

**Steps to take**:
1. Immediately investigate the scope of the error
2. Notify co-authors and affected parties
3. Assess impact on published results
4. Issue corrections or retractions as appropriate
5. Document lessons learned

**Do not**:
- Hide or downplay errors
- Delay reporting
- Shift blame

### 11.2 If Ethical Concerns Arise

**Report to**:
- Project lead
- Institution's research ethics board
- Relevant oversight committees

**Document**:
- Nature of concern
- Actions taken
- Resolution

---

## 12. Checklist for Research Output

Before publishing or sharing results:

- [ ] All data is simulation-generated (no fabrication)
- [ ] Limitations clearly stated
- [ ] Not claiming full brain emulation
- [ ] Not claiming real-world validation unless performed
- [ ] Third-party code properly attributed
- [ ] License and copyright notices included
- [ ] No military or weapons applications
- [ ] Reproducibility package complete and tested
- [ ] Metadata includes software versions and seeds
- [ ] Statistical methods appropriate and documented
- [ ] Figures honest and clearly labeled
- [ ] Disclaimers about simulation-only nature included
- [ ] AI assistance disclosed (if applicable)
- [ ] Ethical review completed

---

## 13. Educational Use

### 13.1 Teaching and Outreach

**CHIMERA is suitable for**:
- University courses on robotics, control, AI
- Demonstrations of bio-inspired computing
- Hackathons and competitions (like Kiroween 2026!)
- Public engagement with science

**Educational materials should**:
- Emphasize learning goals
- Provide clear documentation
- Include exercises and examples
- Avoid hype or unrealistic claims

### 13.2 Responsible Messaging

**When presenting to public**:
- Focus on scientific curiosity and discovery
- Explain limitations honestly
- Avoid "killer drone" or dystopian framing
- Highlight positive applications (search & rescue, environment)
- Welcome questions and skepticism

---

## 14. Long-Term Stewardship

### 14.1 Maintenance Commitment

**Project maintainers should**:
- Respond to issues and bug reports
- Keep dependencies up to date (security patches)
- Update documentation as code evolves
- Support reproducibility of published results
- Archive old versions for historical experiments

### 14.2 Sunsetting Plan

**If project is discontinued**:
- Archive code in permanent repository (Zenodo, Software Heritage)
- Document final state and known issues
- Point users to alternative tools
- Maintain reproducibility of published results

---

## 15. Compliance

### 15.1 Regulatory Awareness

**Researchers should be aware of**:
- Export control regulations (ITAR, EAR) for autonomous systems
- Drone regulations in their jurisdiction
- Data protection laws (GDPR, etc.) if collecting data
- Institutional policies on dual-use research

**CHIMERA currently**:
- Is simulation-only (no export control concerns)
- Collects no personal data
- Is intended for civilian research only

### 15.2 Institutional Review

**If extending CHIMERA to**:
- Human subjects research (testing interfaces, user studies)
- Real-world flight (even with test drones)
- Collaboration with industry or government

**Then**:
- Seek institutional review board (IRB) approval
- Consult legal and ethics advisors
- Document compliance procedures

---

**This document is a living guideline. Update as ethical norms, regulations, and project scope evolve.**

**Document Version**: 1.0  
**Last Updated**: 2026-11-10  
**Owner**: CHIMERA Research Team  
**Review Period**: Annually or before major publications
