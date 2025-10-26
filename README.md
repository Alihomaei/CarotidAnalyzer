# Carotid Analyzer - Description

## What is Carotid Analyzer?

Carotid Analyzer is a clinical research tool for quantitative assessment of carotid artery bifurcations from 3D reconstructed models. Built as a 3D Slicer extension, it automates the measurement of key vascular parameters that are typically assessed manually, reducing analysis time and improving reproducibility.

## Clinical Context

Carotid artery stenosis is a major risk factor for stroke. Accurate quantification of vessel geometry, including stenosis severity and bifurcation morphology, is crucial for:
- Risk stratification in patients with carotid atherosclerosis
- Pre-operative planning for carotid endarterectomy or stenting
- Research studies on hemodynamics and plaque progression
- Monitoring treatment outcomes

Traditional assessment relies on 2D imaging modalities (ultrasound, CTA, MRA) with manual measurements that are time-consuming and operator-dependent. This tool enables comprehensive 3D geometric analysis from reconstructed vessel surfaces.

## Key Capabilities

**Vascular Geometry Analysis:**
- Automated centerline extraction along the common, internal, and external carotid arteries
- Continuous diameter and cross-sectional area measurements along the vessel length
- Stenosis quantification using proximal reference segments (NASCET-style)
- Bifurcation angle measurement between ICA and ECA branches

**Calcification Quantification:**
- Volumetric measurement of vascular calcifications
- Automatic assignment of calcifications to arterial side (right/left)
- Component-wise analysis for distributed calcifications
- Surface area and dimensional measurements

**Data Output:**
- Structured JSON format for integration with analysis pipelines
- CSV tables for statistical analysis and visualization
- Point-by-point centerline data for hemodynamic simulations
- Visualization of centerlines overlaid on vessel geometry

## Typical Workflow

1. Acquire CT angiography or MR angiography data
2. Segment and reconstruct carotid arteries as STL meshes
3. (Optional) Segment calcifications as separate STL mesh
4. Load meshes into 3D Slicer
5. Place anatomical landmarks (3 points per side)
6. Run automated analysis
7. Export quantitative results for further analysis

## Target Users

- Vascular surgeons and interventional radiologists
- Cardiovascular researchers
- Biomedical engineers studying vascular biomechanics
- Medical imaging scientists
- Clinical researchers conducting retrospective or prospective studies

## Technical Approach

The module implements a pure VTK-based solution without external dependencies beyond 3D Slicer's core libraries. Centerlines are computed using geodesic path algorithms on the vessel surface mesh, with radius estimation based on local surface geometry. The approach is robust to variations in mesh quality and does not require preprocessing or mesh smoothing.

## Research Applications

This tool has been designed for research use cases including:
- Correlation studies between geometry and clinical outcomes
- Computational fluid dynamics (CFD) preprocessing
- Machine learning feature extraction from vascular geometry
- Population-based morphological analysis
- Longitudinal studies of disease progression

## Validation and Quality Control

Users should validate results by:
- Comparing measurements to source imaging data
- Visual inspection of computed centerlines
- Checking stenosis values against established clinical criteria
- Verifying calcification assignments in ambiguous cases

The module provides visualization of all computed geometry directly in 3D Slicer for quality control.

## Future Development

Planned enhancements include:
- Multi-vessel analysis (vertebral arteries, Circle of Willis)
- Hemodynamic parameter estimation
- Integration with computational fluid dynamics tools
- Machine learning-based stenosis classification
- Automated report generation

## Getting Started

See the [Installation](#installation) and [Usage](#usage) sections in the README for detailed instructions.
```

## One-Liner (for social media/quick reference):
```
Automated 3D analysis of carotid bifurcations: centerlines, stenosis, angles, and calcifications from STL meshes in 3D Slicer
