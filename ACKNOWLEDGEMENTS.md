# SilentGuard — Development Transparency and Acknowledgements

**Team:** TwinCore Crew  
**Members:** Kaan Dökmen and Kerem Dökmen  
**Competition:** BlindSpot Hackathon 2026  
**Key phrase:** After the Headlines

## 1. Development transparency

SilentGuard is an accessibility-focused emergency monitoring and communication research prototype. Its purpose is to explore how assistance can be coordinated when a person cannot hear, process or respond to a conventional alarm. The development process benefited from AI-assisted coding, research resources, pretrained models, public datasets, open-source software and substantive mentor guidance. We do not claim independent authorship of every component or line of code.

## 2. Artificial intelligence assistance

### ChatGPT — OpenAI

Source: https://chatgpt.com/

ChatGPT supported problem framing, interpretation of the competition theme, background research guidance, investigation of existing accessibility technologies, dataset and model recommendations, architecture planning, detailed coding-agent prompts, emergency communication workflows, accessibility requirements, conceptual interface mockups, testing strategies, independent audit instructions, analysis of reported results, corrective development instructions, English documentation, submission responses and video narration planning. It provided guidance and design references rather than directly operating the local development environment during these consultations.

### Cursor

Source: https://cursor.com/

Cursor was used for AI-assisted code generation, modification, integration, debugging and testing. Reported development activities included backend and frontend implementation, audio classification, physiological signal processing, WESAD replay, model integration, emergency event management, database persistence, real-time communication, microphone and location integration, user/central/family interfaces, accessibility improvements, automated tests, technical audits and corrective implementation. These activities do not imply that every associated feature passed acceptance testing.

### Google Antigravity

Source: https://antigravity.google/

Antigravity was used in the student team's AI-assisted development workflow to interpret technical requirements and support implementation. Specific contributions should be established from actual agent records, student confirmation and repository history rather than assumed. Git history alone does not establish who authored every line of code.

### Collaborative workflow

The process combined human decisions, AI-assisted research and planning, coding-agent implementation, testing, critical review, debugging and documentation. AI-generated and AI-modified code forms part of the project. AI reports were not automatically accepted as proof of functionality: independent audits identified integration failures and model disagreements, which informed subsequent corrections. No unsupported percentage of human-written or AI-generated code is claimed.

## 3. Human contributions and mentor guidance

The student team participated in project development and competition preparation. Individual contributions by Kaan Dökmen and Kerem Dökmen should be confirmed against their actual work and development records; precise individual authorship is not established by this document.

Mentor support included project planning, research guidance, technical architecture recommendations, preparation and refinement of coding-agent prompts, accessibility evaluation, review of development reports, identification of implementation failures, testing strategy and competition documentation and presentation guidance. This was substantive technical and methodological assistance, not merely administrative support.

## 4. Machine learning components

### YAMNet

Source: https://www.tensorflow.org/hub/tutorials/yamnet

An externally developed pretrained audio classification model integrated for environmental sound analysis and potential emergency alarm recognition. The team did not train the original YAMNet model from scratch.

### Experimental Logistic Regression classifier

A secondary classifier was trained using audio embeddings and Logistic Regression to investigate distinctions between emergency-related alarms and other sounds. An independent audit found that it classified the s0800 smoke detector recording as negative while YAMNet identified a potential alarm. It is therefore an experimental component, not a universally reliable alarm detector. Any subsequent improvement requires separate evidence.

### Random Forest

A Random Forest model was trained on physiological features extracted from WESAD. Reported evaluation used leave-one-subject-out validation to reduce participant-related leakage. Recorded WESAD replay and Random Forest output were demonstrated in the supplied audit. This is not a clinically validated model for seizure detection, autistic meltdowns or medical emergencies.

## 5. Research datasets

| Dataset | Source and publication | Role |
|---|---|---|
| WESAD | https://archive.ics.uci.edu/dataset/465/wesad — Schmidt et al. (2018), Introducing WESAD, a Multimodal Dataset for Wearable Stress and Affect Detection. DOI: https://doi.org/10.1145/3242969.3242985 | Recorded physiological and motion signals from 15 participants; feature extraction, Random Forest training, evaluation and replay. |
| ESC-50 | https://github.com/karolpiczak/ESC-50 — Piczak (2015), ESC: Dataset for Environmental Sound Classification. DOI: https://doi.org/10.1145/2733373.2806390 | 2,000 recordings in 50 environmental sound categories; acoustic experiments and classifier development. |
| UrbanSound8K | https://urbansounddataset.weebly.com/urbansound8k.html — Salamon, Jacoby and Bello (2014), A Dataset and Taxonomy for Urban Sound Research. DOI: https://doi.org/10.1145/2647868.2655045 | 8,732 urban sound excerpts; environmental sound and siren classification experiments. |
| Additional alarm recordings | https://bigsoundbank.com/ | Fire and smoke alarm experiments, including the s0800 recording. Individual recording credits and licenses must follow the dataset manifest. |

WESAD replay is recorded physiological data, not a physical smartwatch connection. WESAD does not specifically represent autistic meltdowns, epileptic seizures or disaster conditions. Environmental audio and physiological recordings are independent sources, not synchronized recordings of the same real emergency. Dataset redistribution is subject to the respective licenses.

## 6. Software technologies and infrastructure

The following inventory reflects reported development activities, not a guarantee of fully operational features.

| Technology | Purpose |
|---|---|
| Python | Backend logic, signal processing and machine learning |
| FastAPI and Uvicorn | API services and application server |
| TensorFlow and YAMNet | Pretrained audio model execution |
| Scikit-learn | Logistic Regression, Random Forest, preprocessing and evaluation |
| NumPy and Pandas | Numerical processing and data analysis |
| SQLite | Local persistence and emergency event records |
| WebSockets | Real-time communication between application interfaces |
| HTML, CSS and JavaScript | Browser interfaces and interaction |
| Browser MediaDevices API | Permission-based microphone capture |
| Browser Geolocation API | Permission-based device location retrieval |
| Git | Version control, change tracking and recovery |
| GitHub | Repository management, documentation and source publication |
| GitHub Pages | Static project presentation |
| Windows Batch and PowerShell | Local setup and execution support |

Repository: https://github.com/dokmenkaan-lab/SilentGuard

Project presentation: https://dokmenkaan-lab.github.io/SilentGuard/

GitHub Pages does not independently execute Python, FastAPI or server-side machine learning models. A functional public backend requires separate deployment and verification. Local startup scripts support the local prototype.

## 7. External video attribution

Original source: https://www.youtube.com/watch?v=PhXgUbWfSN8

Excerpt duration: approximately 13 seconds.

An excerpt from this third-party video was incorporated into the competition presentation to illustrate accessibility challenges associated with distressing alarm sounds. The footage was not produced by TwinCore Crew and is not presented as clinical evidence, original experimental data or proof of SilentGuard's effectiveness. We do not claim ownership of the footage or audio or make an independent medical diagnosis concerning the individual depicted.

The original title, creator, exact excerpt timestamps, license and usage permission have not been independently verified for this document. Attribution and short duration do not establish permission. Verify the necessary rights before public distribution; if they cannot be established, replace the excerpt with appropriately licensed or original material. Do not redistribute the original video through the repository without the necessary rights.

## 8. Scientific research and existing solutions

Research and technology references informing the project include:

- UNDRR, 2023 Global Survey on Persons with Disabilities and Disasters: https://www.undrr.org/
- NFPA, Fire Alarms and People with Autism Spectrum Disorders: https://www.nfpa.org/
- Apple Sound Recognition: https://support.apple.com/guide/iphone/use-sound-recognition-iphf2dc33312/ios
- Google Sound Notifications: https://support.google.com/accessibility/android/answer/10092548

The accessibility challenges highlighted by the 2023 earthquakes in Türkiye provide the context for After the Headlines. Existing tools already address environmental sound recognition. SilentGuard does not claim that sound recognition, wearable monitoring, location sharing or emergency notifications are individually new inventions.

## 9. Intended project contribution

SilentGuard explores the integration of acoustic recognition, physiological context, authorized location, accessible warnings, emergency event management, central monitoring, family communication, response tracking, escalation and notification acknowledgement. The intended contribution is the communication workflow after detection, especially when a user cannot request help. Its achievement must be assessed against demonstrated functionality, not architectural intentions alone.

## 10. Previous work and competition development

The broader accessibility problem and wearable emergency warning concept had been explored in earlier research and project work before the hackathon. This prior context must be distinguished from competition-period implementation. Any reused project-specific code, models, datasets, designs or documentation must be identified using actual development records and team confirmation. This document does not establish whether particular prior artifacts were reused or whether all external assistance satisfies competition rules. Public pretrained models and research datasets are acknowledged separately. Competition eligibility must be assessed against the actual rules and disclosed development history.

## 11. Verification status and limitations

The supplied independent audit reported successful file-based YAMNet inference on s0800, rejection of an ESC-50 dog clip as a building alarm, execution of the secondary classifier, WESAD replay and Random Forest output, and an event appearing in My Safety and Central Command without refresh. The same audit reported failure of family event synchronization and consistent user/location identity. Fresh device geolocation, physical-speaker microphone recognition, automatic monitoring resumption and independent manual SOS were not verified. Physical smartwatch integration, SMS/email/push delivery and a working public backend were not implemented at that audit stage. Subsequent corrections were initiated but are not independently verified in this document. The latest actual acceptance-test evidence should supersede this snapshot where available.

SilentGuard is a research prototype, not a certified emergency response system or medical diagnostic device. Acoustic classification does not confirm an actual disaster. Physiological signals do not establish medical emergencies or safety. Browser monitoring depends on permissions, connectivity and browser lifecycle restrictions. Location may be approximate, unavailable or stale. In-app notifications do not guarantee delivery to disconnected recipients. Notification acknowledgement does not establish user safety. Central Command is not an official emergency service. Clinical effectiveness and real-world reliability have not been established.

## 12. Licensing and intellectual property

Third-party datasets, models, libraries, recordings, video excerpts, map resources and other assets remain subject to their respective licenses and attribution requirements. Public availability does not automatically permit redistribution. Any repository license covers only materials for which contributors possess the necessary rights. Preserve third-party notices and do not publish private health or location data, credentials or unauthorized media.

## 13. Final acknowledgement

We acknowledge the contributions of AI tools, researchers, dataset creators, open-source developers, external content creators and mentors. We aim to communicate the development process, technical achievements and limitations accurately.

**What happens when the person receiving an emergency warning cannot respond?**

**Safety should not depend on how you hear or react.**

TwinCore Crew — Kaan Dökmen & Kerem Dökmen
