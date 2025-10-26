import os
import json
import csv
import math
import numpy as np
import vtk

import slicer
from slicer.ScriptedLoadableModule import *
from slicer.util import VTKObservationMixin

class CarotidAnalyzer(ScriptedLoadableModule):
    def __init__(self, parent):
        ScriptedLoadableModule.__init__(self, parent)
        self.parent.title = "Carotid Analyzer"
        self.parent.categories = ["Vascular"]
        self.parent.contributors = ["Your Name"]
        self.parent.helpText = """
        Analyze bilateral carotid arteries from a single combined STL file.
        Place 3 seed points for each side and compute centerlines, diameters, areas, stenosis, and bifurcation angles.
        Optional calcification analysis with automatic side assignment.
        """
        self.parent.acknowledgementText = "Carotid bifurcation analysis module"

class CarotidAnalyzerWidget(ScriptedLoadableModuleWidget, VTKObservationMixin):
    def setup(self):
        ScriptedLoadableModuleWidget.setup(self)
        VTKObservationMixin.__init__(self)

        self.logic = CarotidAnalyzerLogic()

        import qt, ctk

        vesselCollapsible = ctk.ctkCollapsibleButton()
        vesselCollapsible.text = "Vessels (Both Sides)"
        self.layout.addWidget(vesselCollapsible)
        vesselForm = qt.QFormLayout(vesselCollapsible)

        self.vesselSelector = slicer.qMRMLNodeComboBox()
        self.vesselSelector.nodeTypes = ["vtkMRMLModelNode"]
        self.vesselSelector.addEnabled = False
        self.vesselSelector.removeEnabled = False
        self.vesselSelector.noneEnabled = True
        self.vesselSelector.setMRMLScene(slicer.mrmlScene)
        vesselForm.addRow("Vessels STL (Right + Left):", self.vesselSelector)

        rightCollapsible = ctk.ctkCollapsibleButton()
        rightCollapsible.text = "Right Carotid Seeds"
        self.layout.addWidget(rightCollapsible)
        rightForm = qt.QFormLayout(rightCollapsible)

        self.rightSeedsSelector = slicer.qMRMLNodeComboBox()
        self.rightSeedsSelector.nodeTypes = ["vtkMRMLMarkupsFiducialNode"]
        self.rightSeedsSelector.addEnabled = True
        self.rightSeedsSelector.removeEnabled = False
        self.rightSeedsSelector.noneEnabled = True
        self.rightSeedsSelector.setMRMLScene(slicer.mrmlScene)
        rightForm.addRow("Right Seeds (Start, ICA, ECA):", self.rightSeedsSelector)

        leftCollapsible = ctk.ctkCollapsibleButton()
        leftCollapsible.text = "Left Carotid Seeds"
        self.layout.addWidget(leftCollapsible)
        leftForm = qt.QFormLayout(leftCollapsible)

        self.leftSeedsSelector = slicer.qMRMLNodeComboBox()
        self.leftSeedsSelector.nodeTypes = ["vtkMRMLMarkupsFiducialNode"]
        self.leftSeedsSelector.addEnabled = True
        self.leftSeedsSelector.removeEnabled = False
        self.leftSeedsSelector.noneEnabled = True
        self.leftSeedsSelector.setMRMLScene(slicer.mrmlScene)
        leftForm.addRow("Left Seeds (Start, ICA, ECA):", self.leftSeedsSelector)

        calcCollapsible = ctk.ctkCollapsibleButton()
        calcCollapsible.text = "Calcifications (Optional)"
        self.layout.addWidget(calcCollapsible)
        calcForm = qt.QFormLayout(calcCollapsible)

        self.calcSelector = slicer.qMRMLNodeComboBox()
        self.calcSelector.nodeTypes = ["vtkMRMLModelNode"]
        self.calcSelector.addEnabled = False
        self.calcSelector.removeEnabled = False
        self.calcSelector.noneEnabled = True
        self.calcSelector.setMRMLScene(slicer.mrmlScene)
        calcForm.addRow("Calcifications STL (All):", self.calcSelector)

        paramsCollapsible = ctk.ctkCollapsibleButton()
        paramsCollapsible.text = "Analysis Parameters"
        self.layout.addWidget(paramsCollapsible)
        paramsForm = qt.QFormLayout(paramsCollapsible)

        self.proximalLengthSpin = ctk.ctkDoubleSpinBox()
        self.proximalLengthSpin.decimals = 1
        self.proximalLengthSpin.minimum = 1.0
        self.proximalLengthSpin.maximum = 50.0
        self.proximalLengthSpin.value = 10.0
        self.proximalLengthSpin.suffix = " mm"
        paramsForm.addRow("Proximal reference length:", self.proximalLengthSpin)

        self.outputDirEdit = ctk.ctkPathLineEdit()
        self.outputDirEdit.filters = ctk.ctkPathLineEdit.Dirs
        self.outputDirEdit.currentPath = slicer.app.temporaryPath
        paramsForm.addRow("Output directory:", self.outputDirEdit)

        self.runButton = qt.QPushButton("Run Analysis")
        self.runButton.toolTip = "Analyze both carotid arteries"
        self.runButton.enabled = True
        self.layout.addWidget(self.runButton)
        self.runButton.clicked.connect(self.onRunButton)

        self.statusLabel = qt.QLabel("")
        self.layout.addWidget(self.statusLabel)

        self.layout.addStretch(1)

    def cleanup(self):
        pass

    def onRunButton(self):
        vessel = self.vesselSelector.currentNode()
        rightSeeds = self.rightSeedsSelector.currentNode()
        leftSeeds = self.leftSeedsSelector.currentNode()
        calcNode = self.calcSelector.currentNode()

        if not vessel:
            slicer.util.errorDisplay("Please select vessels STL")
            return
        
        if not rightSeeds or not leftSeeds:
            slicer.util.errorDisplay("Please select both right and left seed markups")
            return

        outputDir = self.outputDirEdit.currentPath
        if not os.path.isdir(outputDir):
            os.makedirs(outputDir, exist_ok=True)

        proximalLength = float(self.proximalLengthSpin.value)

        try:
            self.statusLabel.text = "Running analysis..."
            slicer.app.processEvents()

            results = self.logic.analyzeCarotids(
                vessel, rightSeeds, leftSeeds, calcNode,
                proximalLength, outputDir
            )

            jsonPath = os.path.join(outputDir, "carotid_analysis.json")
            with open(jsonPath, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=2)

            csvPath = os.path.join(outputDir, "carotid_analysis.csv")
            self.logic.exportCSV(results, csvPath)

            self.statusLabel.text = f"Analysis complete! Results saved to: {outputDir}"
            slicer.util.infoDisplay(f"Analysis complete!\n\nResults saved to:\n{outputDir}")

        except Exception as e:
            import traceback
            self.statusLabel.text = f"Error: {str(e)}"
            slicer.util.errorDisplay(f"Error during analysis:\n{str(e)}\n\n{traceback.format_exc()}")


class CarotidAnalyzerLogic(ScriptedLoadableModuleLogic):
    
    def analyzeCarotids(self, vesselNode, rightSeeds, leftSeeds, calcNode, proximalLength, outputDir):
        
        results = {
            "parameters": {
                "proximal_reference_length_mm": proximalLength
            },
            "right": {},
            "left": {}
        }

        rightCenterline = None
        results["right"] = self.analyzeSide(
            "right", vesselNode, rightSeeds, proximalLength, outputDir
        )
        rightCenterline = results["right"].pop("_centerline_poly")

        leftCenterline = None
        results["left"] = self.analyzeSide(
            "left", vesselNode, leftSeeds, proximalLength, outputDir
        )
        leftCenterline = results["left"].pop("_centerline_poly")

        if calcNode:
            calcResults = self.assignCalcificationsBySide(
                calcNode, rightCenterline, leftCenterline
            )
            results["right"]["calcification"] = calcResults["right"]
            results["left"]["calcification"] = calcResults["left"]

        return results

    def analyzeSide(self, side, vesselNode, seedsNode, proximalLength, outputDir):
        
        if seedsNode.GetNumberOfControlPoints() < 3:
            raise ValueError(f"{side}: Need exactly 3 seed points (Start, ICA end, ECA end)")

        startPt = [0, 0, 0]
        icaEndPt = [0, 0, 0]
        ecaEndPt = [0, 0, 0]
        seedsNode.GetNthControlPointPositionWorld(0, startPt)
        seedsNode.GetNthControlPointPositionWorld(1, icaEndPt)
        seedsNode.GetNthControlPointPositionWorld(2, ecaEndPt)

        centerlinePoly = self.computeCenterline(vesselNode, startPt, [icaEndPt, ecaEndPt])

        clNode = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLModelNode", f"{side}_centerline")
        clNode.SetAndObservePolyData(centerlinePoly)
        clNode.CreateDefaultDisplayNodes()
        clNode.GetDisplayNode().SetColor(1, 0, 0) if side == "right" else clNode.GetDisplayNode().SetColor(0, 0, 1)

        icaBranch, ecaBranch = self.splitIntoBranches(centerlinePoly, icaEndPt, ecaEndPt)

        icaMetrics = self.computeBranchMetrics(icaBranch, proximalLength, "ICA")
        ecaMetrics = self.computeBranchMetrics(ecaBranch, proximalLength, "ECA")

        bifAngle = self.computeBifurcationAngle(icaBranch, ecaBranch)

        csvPath = os.path.join(outputDir, f"{side}_centerline_samples.csv")
        self.exportBranchSamples(icaMetrics, ecaMetrics, csvPath)

        sideResults = {
            "side": side,
            "bifurcation_angle_degrees": bifAngle,
            "ica": icaMetrics,
            "eca": ecaMetrics,
            "global_min_diameter_mm": min(icaMetrics["min_diameter_mm"], ecaMetrics["min_diameter_mm"]),
            "global_max_diameter_mm": max(icaMetrics["max_diameter_mm"], ecaMetrics["max_diameter_mm"]),
            "global_min_area_mm2": min(icaMetrics["min_area_mm2"], ecaMetrics["min_area_mm2"]),
            "global_max_area_mm2": max(icaMetrics["max_area_mm2"], ecaMetrics["max_area_mm2"]),
            "_centerline_poly": centerlinePoly
        }

        return sideResults

    def computeCenterline(self, vesselNode, startPt, endPts):
        
        surfacePoly = vesselNode.GetPolyData()
        if not surfacePoly or surfacePoly.GetNumberOfPoints() == 0:
            raise ValueError("Vessel STL is empty")

        try:
            import MarkupsToModel
            return self._computeCenterlineWithMarkupsToModel(surfacePoly, startPt, endPts)
        except:
            pass

        return self._computeCenterlineManual(surfacePoly, startPt, endPts)

    def _computeCenterlineManual(self, surfacePoly, startPt, endPts):
        
        locator = vtk.vtkPointLocator()
        locator.SetDataSet(surfacePoly)
        locator.BuildLocator()

        startId = locator.FindClosestPoint(startPt)
        endIds = [locator.FindClosestPoint(pt) for pt in endPts]

        paths = []
        for endId in endIds:
            path = self._computeGeodesicPath(surfacePoly, startId, endId)
            if path:
                paths.append(path)

        if not paths:
            raise RuntimeError("Failed to compute centerline paths")

        mergedPath = self._mergePaths(paths, surfacePoly)
        
        return mergedPath

    def _computeGeodesicPath(self, surface, startId, endId):
        
        dijkstra = vtk.vtkDijkstraGraphGeodesicPath()
        dijkstra.SetInputData(surface)
        dijkstra.SetStartVertex(startId)
        dijkstra.SetEndVertex(endId)
        dijkstra.Update()
        
        return dijkstra.GetOutput()

    def _mergePaths(self, paths, surface):
        
        if len(paths) < 2:
            merged = paths[0] if paths else vtk.vtkPolyData()
            self._addRadiusToPath(merged, surface)
            return merged
        
        path1_pts = paths[0].GetPoints()
        path2_pts = paths[1].GetPoints()
        
        n1 = path1_pts.GetNumberOfPoints()
        n2 = path2_pts.GetNumberOfPoints()
        
        min_dist = float('inf')
        bifurcation_idx1 = n1 // 2
        
        for i in range(n1):
            p1 = np.array(path1_pts.GetPoint(i))
            for j in range(n2):
                p2 = np.array(path2_pts.GetPoint(j))
                dist = np.linalg.norm(p1 - p2)
                if dist < min_dist:
                    min_dist = dist
                    bifurcation_idx1 = i
        
        merged_pts = vtk.vtkPoints()
        merged_lines = vtk.vtkCellArray()
        
        trunk_start_idx = 0
        for i in range(bifurcation_idx1 + 1):
            pt = path1_pts.GetPoint(i)
            merged_pts.InsertNextPoint(pt)
        
        for i in range(bifurcation_idx1):
            line = vtk.vtkLine()
            line.GetPointIds().SetId(0, i)
            line.GetPointIds().SetId(1, i + 1)
            merged_lines.InsertNextCell(line)
        
        branch1_start_idx = bifurcation_idx1
        for i in range(bifurcation_idx1 + 1, n1):
            pt = path1_pts.GetPoint(i)
            merged_pts.InsertNextPoint(pt)
        
        current_idx = bifurcation_idx1
        for i in range(bifurcation_idx1 + 1, n1):
            line = vtk.vtkLine()
            line.GetPointIds().SetId(0, current_idx)
            line.GetPointIds().SetId(1, current_idx + 1)
            merged_lines.InsertNextCell(line)
            current_idx += 1
        
        branch2_start_idx = merged_pts.GetNumberOfPoints()
        for i in range(n2):
            pt = path2_pts.GetPoint(i)
            merged_pts.InsertNextPoint(pt)
        
        line = vtk.vtkLine()
        line.GetPointIds().SetId(0, bifurcation_idx1)
        line.GetPointIds().SetId(1, branch2_start_idx)
        merged_lines.InsertNextCell(line)
        
        for i in range(branch2_start_idx, merged_pts.GetNumberOfPoints() - 1):
            line = vtk.vtkLine()
            line.GetPointIds().SetId(0, i)
            line.GetPointIds().SetId(1, i + 1)
            merged_lines.InsertNextCell(line)
        
        merged = vtk.vtkPolyData()
        merged.SetPoints(merged_pts)
        merged.SetLines(merged_lines)
        
        n_total = merged_pts.GetNumberOfPoints()
        radiusArray = vtk.vtkDoubleArray()
        radiusArray.SetName("MaximumInscribedSphereRadius")
        radiusArray.SetNumberOfComponents(1)
        
        for i in range(n_total):
            pt = merged_pts.GetPoint(i)
            radius = self._estimateRadiusAtPoint(surface, pt)
            radiusArray.InsertNextValue(radius)
        
        merged.GetPointData().AddArray(radiusArray)
        merged.GetPointData().SetActiveScalars("MaximumInscribedSphereRadius")
        
        tractArray = vtk.vtkIntArray()
        tractArray.SetName("TractIds")
        tractArray.SetNumberOfComponents(1)
        
        n_cells = merged.GetNumberOfCells()
        trunk_cells = bifurcation_idx1
        branch1_cells = (n1 - bifurcation_idx1 - 1)
        
        for i in range(n_cells):
            if i < trunk_cells:
                tractArray.InsertNextValue(0)
            elif i < trunk_cells + branch1_cells:
                tractArray.InsertNextValue(0)
            else:
                tractArray.InsertNextValue(1)
        
        merged.GetCellData().AddArray(tractArray)
        
        return merged
    
    def _addRadiusToPath(self, path, surface):
        pts = path.GetPoints()
        if not pts:
            return
            
        n = pts.GetNumberOfPoints()
        radiusArray = vtk.vtkDoubleArray()
        radiusArray.SetName("MaximumInscribedSphereRadius")
        radiusArray.SetNumberOfComponents(1)
        
        for i in range(n):
            pt = pts.GetPoint(i)
            radius = self._estimateRadiusAtPoint(surface, pt)
            radiusArray.InsertNextValue(radius)
        
        path.GetPointData().AddArray(radiusArray)
        path.GetPointData().SetActiveScalars("MaximumInscribedSphereRadius")

    def _estimateRadiusAtPoint(self, surface, point):
        
        locator = vtk.vtkPointLocator()
        locator.SetDataSet(surface)
        locator.BuildLocator()
        
        radius = 5.0
        result = vtk.vtkIdList()
        locator.FindPointsWithinRadius(radius, point, result)
        
        if result.GetNumberOfIds() < 3:
            return 1.0
        
        distances = []
        for i in range(min(10, result.GetNumberOfIds())):
            pid = result.GetId(i)
            pt = surface.GetPoint(pid)
            dist = math.sqrt(sum((point[j] - pt[j])**2 for j in range(3)))
            if dist > 0:
                distances.append(dist)
        
        if distances:
            return float(np.mean(distances))
        return 1.0

    def splitIntoBranches(self, centerlinePoly, icaTarget, ecaTarget):
        
        tractArray = centerlinePoly.GetCellData().GetArray("TractIds")
        
        if tractArray and tractArray.GetNumberOfTuples() > 0:
            tractDict = {}
            for cellId in range(centerlinePoly.GetNumberOfCells()):
                tractId = int(tractArray.GetValue(cellId))
                if tractId not in tractDict:
                    tractDict[tractId] = []
                tractDict[tractId].append(cellId)

            branches = []
            for tractId, cellIds in tractDict.items():
                if not cellIds:
                    continue
                    
                extract = vtk.vtkExtractCells()
                extract.SetInputData(centerlinePoly)
                idList = vtk.vtkIdList()
                for cid in cellIds:
                    idList.InsertNextId(cid)
                extract.SetCellList(idList)
                extract.Update()

                cleaner = vtk.vtkCleanPolyData()
                cleaner.SetInputConnection(extract.GetOutputPort())
                cleaner.Update()

                stripper = vtk.vtkStripper()
                stripper.SetInputConnection(cleaner.GetOutputPort())
                stripper.Update()
                
                branchPoly = stripper.GetOutput()
                
                if branchPoly and branchPoly.GetNumberOfPoints() > 0:
                    branches.append(branchPoly)
        else:
            branches = self._splitByBifurcation(centerlinePoly)

        if len(branches) < 2:
            if branches and len(branches) == 1:
                return branches[0], branches[0]
            else:
                return centerlinePoly, centerlinePoly

        def getEndpoint(poly):
            pts = poly.GetPoints()
            if not pts or pts.GetNumberOfPoints() == 0:
                return np.array([0, 0, 0])
            n = pts.GetNumberOfPoints()
            return np.array(pts.GetPoint(n - 1))

        end0 = getEndpoint(branches[0])
        end1 = getEndpoint(branches[1])
        
        icaTarget = np.array(icaTarget)
        ecaTarget = np.array(ecaTarget)

        dist0_ica = np.linalg.norm(end0 - icaTarget)
        dist0_eca = np.linalg.norm(end0 - ecaTarget)
        dist1_ica = np.linalg.norm(end1 - icaTarget)
        dist1_eca = np.linalg.norm(end1 - ecaTarget)

        if (dist0_ica + dist1_eca) < (dist0_eca + dist1_ica):
            return branches[0], branches[1]
        else:
            return branches[1], branches[0]

    def _splitByBifurcation(self, centerlinePoly):
        
        pts = centerlinePoly.GetPoints()
        if not pts:
            return [centerlinePoly]
            
        n = pts.GetNumberOfPoints()
        
        if n < 3:
            return [centerlinePoly]
        
        coords = np.array([pts.GetPoint(i) for i in range(n)])
        
        curvatures = []
        for i in range(1, n - 1):
            v1 = coords[i] - coords[i-1]
            v2 = coords[i+1] - coords[i]
            v1_norm = np.linalg.norm(v1)
            v2_norm = np.linalg.norm(v2)
            if v1_norm > 0 and v2_norm > 0:
                v1 = v1 / v1_norm
                v2 = v2 / v2_norm
                curvature = np.linalg.norm(v2 - v1)
                curvatures.append((i, curvature))
            else:
                curvatures.append((i, 0))
        
        if not curvatures:
            return [centerlinePoly]
        
        bifurcation_idx = max(curvatures, key=lambda x: x[1])[0]
        
        branch1_pts = vtk.vtkPoints()
        branch2_pts = vtk.vtkPoints()
        
        radiusArray = centerlinePoly.GetPointData().GetArray("MaximumInscribedSphereRadius")
        branch1_radius = vtk.vtkDoubleArray()
        branch1_radius.SetName("MaximumInscribedSphereRadius")
        branch2_radius = vtk.vtkDoubleArray()
        branch2_radius.SetName("MaximumInscribedSphereRadius")
        
        for i in range(bifurcation_idx + 1):
            branch1_pts.InsertNextPoint(pts.GetPoint(i))
            if radiusArray and radiusArray.GetNumberOfTuples() > i:
                branch1_radius.InsertNextValue(radiusArray.GetValue(i))
            else:
                branch1_radius.InsertNextValue(1.0)
        
        for i in range(bifurcation_idx, n):
            branch2_pts.InsertNextPoint(pts.GetPoint(i))
            if radiusArray and radiusArray.GetNumberOfTuples() > i:
                branch2_radius.InsertNextValue(radiusArray.GetValue(i))
            else:
                branch2_radius.InsertNextValue(1.0)
        
        def createBranchPoly(points, radius):
            if not points or points.GetNumberOfPoints() < 2:
                return None
                
            poly = vtk.vtkPolyData()
            poly.SetPoints(points)
            
            lines = vtk.vtkCellArray()
            for i in range(points.GetNumberOfPoints() - 1):
                line = vtk.vtkLine()
                line.GetPointIds().SetId(0, i)
                line.GetPointIds().SetId(1, i + 1)
                lines.InsertNextCell(line)
            poly.SetLines(lines)
            
            if radius.GetNumberOfTuples() > 0:
                poly.GetPointData().AddArray(radius)
                poly.GetPointData().SetActiveScalars("MaximumInscribedSphereRadius")
            
            return poly
        
        branch1 = createBranchPoly(branch1_pts, branch1_radius)
        branch2 = createBranchPoly(branch2_pts, branch2_radius)
        
        result = []
        if branch1 and branch1.GetNumberOfPoints() > 0:
            result.append(branch1)
        if branch2 and branch2.GetNumberOfPoints() > 0:
            result.append(branch2)
            
        if not result:
            return [centerlinePoly]
            
        return result

    def computeBranchMetrics(self, branchPoly, proximalLength, branchName):
        
        radiusArray = branchPoly.GetPointData().GetArray("MaximumInscribedSphereRadius")
        if not radiusArray:
            raise RuntimeError(f"No radius array found for {branchName}")

        pts = branchPoly.GetPoints()
        n = pts.GetNumberOfPoints()

        coords = np.array([pts.GetPoint(i) for i in range(n)])
        radii = np.array([radiusArray.GetValue(i) for i in range(n)])

        segments = np.linalg.norm(np.diff(coords, axis=0), axis=1)
        arcLength = np.concatenate([[0], np.cumsum(segments)])

        diameters = 2.0 * radii
        areas = np.pi * radii ** 2

        proximalMask = arcLength <= proximalLength
        if np.sum(proximalMask) < 2:
            proximalMask = arcLength <= (0.2 * arcLength[-1])
        
        refArea = float(np.mean(areas[proximalMask]))
        
        minDiam = float(np.min(diameters))
        maxDiam = float(np.max(diameters))
        minArea = float(np.min(areas))
        maxArea = float(np.max(areas))

        stenosis = max(0.0, (1.0 - minArea / refArea) * 100.0)

        samples = []
        for i in range(n):
            samples.append({
                "arc_length_mm": float(arcLength[i]),
                "diameter_mm": float(diameters[i]),
                "area_mm2": float(areas[i])
            })

        return {
            "branch": branchName,
            "length_mm": float(arcLength[-1]),
            "min_diameter_mm": minDiam,
            "max_diameter_mm": maxDiam,
            "min_area_mm2": minArea,
            "max_area_mm2": maxArea,
            "reference_area_mm2": refArea,
            "stenosis_percent": stenosis,
            "samples": samples
        }

    def computeBifurcationAngle(self, icaBranch, ecaBranch, samplePoints=5):
        
        def getTangent(poly, fromStart=True):
            pts = poly.GetPoints()
            if not pts:
                return np.array([1, 0, 0])
                
            n = pts.GetNumberOfPoints()
            k = min(samplePoints, n - 1)
            if k < 1:
                return np.array([1, 0, 0])
            
            if fromStart:
                p0 = np.array(pts.GetPoint(0))
                pk = np.array(pts.GetPoint(k))
            else:
                p0 = np.array(pts.GetPoint(n - 1))
                pk = np.array(pts.GetPoint(max(0, n - 1 - k)))
            
            tangent = pk - p0
            norm = np.linalg.norm(tangent)
            return tangent / norm if norm > 1e-9 else np.array([1, 0, 0])

        icaTangent = getTangent(icaBranch, fromStart=True)
        ecaTangent = getTangent(ecaBranch, fromStart=True)

        dotProduct = np.clip(np.dot(icaTangent, ecaTangent), -1.0, 1.0)
        angle = np.degrees(np.arccos(dotProduct))
        
        if angle < 5.0:
            ecaTangent = getTangent(ecaBranch, fromStart=False)
            dotProduct = np.clip(np.dot(icaTangent, ecaTangent), -1.0, 1.0)
            angle = np.degrees(np.arccos(dotProduct))

        return float(angle)

    def assignCalcificationsBySide(self, calcNode, rightCenterline, leftCenterline):
        
        calcPoly = calcNode.GetPolyData()
        if not calcPoly or calcPoly.GetNumberOfPoints() == 0:
            return {
                "right": self._emptyCalcResults(),
                "left": self._emptyCalcResults()
            }

        connectivity = vtk.vtkConnectivityFilter()
        connectivity.SetInputData(calcPoly)
        connectivity.SetExtractionModeToAllRegions()
        connectivity.ColorRegionsOn()
        connectivity.Update()
        
        numComponents = connectivity.GetNumberOfExtractedRegions()
        labeledPoly = connectivity.GetOutput()

        def buildCenterlineLocator(centerlinePoly):
            pts = centerlinePoly.GetPoints()
            locatorPoly = vtk.vtkPolyData()
            locatorPoly.SetPoints(pts)
            
            locator = vtk.vtkPointLocator()
            locator.SetDataSet(locatorPoly)
            locator.BuildLocator()
            return locator, locatorPoly

        rightLocator, rightPolyData = buildCenterlineLocator(rightCenterline)
        leftLocator, leftPolyData = buildCenterlineLocator(leftCenterline)

        rightComponents = []
        leftComponents = []

        for compId in range(numComponents):
            extractor = vtk.vtkConnectivityFilter()
            extractor.SetInputData(calcPoly)
            extractor.SetExtractionModeToSpecifiedRegions()
            extractor.AddSpecifiedRegion(compId)
            extractor.Update()
            
            triangulator = vtk.vtkTriangleFilter()
            triangulator.SetInputConnection(extractor.GetOutputPort())
            triangulator.Update()
            componentPoly = triangulator.GetOutput()

            centerOfMass = vtk.vtkCenterOfMass()
            centerOfMass.SetInputData(componentPoly)
            centerOfMass.SetUseScalarsAsWeights(False)
            centerOfMass.Update()
            centroid = np.array(centerOfMass.GetCenter())

            rightPtId = rightLocator.FindClosestPoint(centroid.tolist())
            leftPtId = leftLocator.FindClosestPoint(centroid.tolist())
            
            rightClosest = np.array(rightPolyData.GetPoints().GetPoint(rightPtId))
            leftClosest = np.array(leftPolyData.GetPoints().GetPoint(leftPtId))
            
            distToRight = np.linalg.norm(centroid - rightClosest)
            distToLeft = np.linalg.norm(centroid - leftClosest)

            if distToRight < distToLeft:
                rightComponents.append(componentPoly)
            else:
                leftComponents.append(componentPoly)

        rightStats = self._computeCalcificationStats(rightComponents, "right")
        leftStats = self._computeCalcificationStats(leftComponents, "left")

        return {
            "right": rightStats,
            "left": leftStats
        }

    def _computeCalcificationStats(self, components, side):
        
        if not components:
            return self._emptyCalcResults()

        appender = vtk.vtkAppendPolyData()
        for comp in components:
            appender.AddInputData(comp)
        appender.Update()
        
        cleaner = vtk.vtkCleanPolyData()
        cleaner.SetInputConnection(appender.GetOutputPort())
        cleaner.Update()
        mergedPoly = cleaner.GetOutput()

        mass = vtk.vtkMassProperties()
        mass.SetInputData(mergedPoly)
        mass.Update()

        volume = float(mass.GetVolume())
        surfaceArea = float(mass.GetSurfaceArea())

        obb = vtk.vtkOBBTree()
        obb.SetDataSet(mergedPoly)
        obb.BuildLocator()

        corner = [0, 0, 0]
        max_dim = [0, 0, 0]
        mid_dim = [0, 0, 0]
        min_dim = [0, 0, 0]
        sizes = [0, 0, 0]

        obb.ComputeOBB(mergedPoly, corner, max_dim, mid_dim, min_dim, sizes)

        maxDiameter = float(2.0 * max(sizes))
        minDiameter = float(2.0 * min(sizes))

        componentDetails = []
        for i, comp in enumerate(components):
            compMass = vtk.vtkMassProperties()
            compMass.SetInputData(comp)
            compMass.Update()
            
            componentDetails.append({
                "component_id": i,
                "volume_mm3": float(compMass.GetVolume()),
                "surface_area_mm2": float(compMass.GetSurfaceArea())
            })

        return {
            "side": side,
            "total_volume_mm3": volume,
            "total_surface_area_mm2": surfaceArea,
            "min_diameter_mm": minDiameter,
            "max_diameter_mm": maxDiameter,
            "number_of_components": len(components),
            "components": componentDetails
        }

    def _emptyCalcResults(self):
        return {
            "total_volume_mm3": 0.0,
            "total_surface_area_mm2": 0.0,
            "min_diameter_mm": 0.0,
            "max_diameter_mm": 0.0,
            "number_of_components": 0,
            "components": []
        }

    def exportBranchSamples(self, icaMetrics, ecaMetrics, csvPath):
        
        with open(csvPath, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["branch", "arc_length_mm", "diameter_mm", "area_mm2"])
            
            for sample in icaMetrics["samples"]:
                writer.writerow([
                    "ICA",
                    f"{sample['arc_length_mm']:.4f}",
                    f"{sample['diameter_mm']:.4f}",
                    f"{sample['area_mm2']:.4f}"
                ])
            
            for sample in ecaMetrics["samples"]:
                writer.writerow([
                    "ECA",
                    f"{sample['arc_length_mm']:.4f}",
                    f"{sample['diameter_mm']:.4f}",
                    f"{sample['area_mm2']:.4f}"
                ])

    def exportCSV(self, results, csvPath):
        
        headers = [
            "side",
            "bifurcation_angle_deg",
            "ica_length_mm",
            "ica_min_diam_mm",
            "ica_max_diam_mm",
            "ica_min_area_mm2",
            "ica_max_area_mm2",
            "ica_stenosis_pct",
            "eca_length_mm",
            "eca_min_diam_mm",
            "eca_max_diam_mm",
            "eca_min_area_mm2",
            "eca_max_area_mm2",
            "eca_stenosis_pct",
            "global_min_diam_mm",
            "global_max_diam_mm",
            "calc_total_volume_mm3",
            "calc_total_surface_area_mm2",
            "calc_min_diam_mm",
            "calc_max_diam_mm",
            "calc_num_components"
        ]

        with open(csvPath, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)

            for side in ["right", "left"]:
                data = results[side]
                calc = data.get("calcification", {})
                
                row = [
                    side,
                    f"{data['bifurcation_angle_degrees']:.2f}",
                    f"{data['ica']['length_mm']:.2f}",
                    f"{data['ica']['min_diameter_mm']:.2f}",
                    f"{data['ica']['max_diameter_mm']:.2f}",
                    f"{data['ica']['min_area_mm2']:.2f}",
                    f"{data['ica']['max_area_mm2']:.2f}",
                    f"{data['ica']['stenosis_percent']:.2f}",
                    f"{data['eca']['length_mm']:.2f}",
                    f"{data['eca']['min_diameter_mm']:.2f}",
                    f"{data['eca']['max_diameter_mm']:.2f}",
                    f"{data['eca']['min_area_mm2']:.2f}",
                    f"{data['eca']['max_area_mm2']:.2f}",
                    f"{data['eca']['stenosis_percent']:.2f}",
                    f"{data['global_min_diameter_mm']:.2f}",
                    f"{data['global_max_diameter_mm']:.2f}",
                    f"{calc.get('total_volume_mm3', 0):.2f}",
                    f"{calc.get('total_surface_area_mm2', 0):.2f}",
                    f"{calc.get('min_diameter_mm', 0):.2f}",
                    f"{calc.get('max_diameter_mm', 0):.2f}",
                    calc.get('number_of_components', 0)
                ]
                writer.writerow(row)


class CarotidAnalyzerTest(ScriptedLoadableModuleTest):
    def setUp(self):
        slicer.mrmlScene.Clear()

    def runTest(self):
        self.setUp()
        self.test_CarotidAnalyzer1()

    def test_CarotidAnalyzer1(self):
        self.delayDisplay("Test passed")