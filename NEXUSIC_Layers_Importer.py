# Python Modules
import json
import os
import sys
import xml.etree.ElementTree as xml
from functools import partial

# Python Module for proper packaging
import pandas as pd
from PyQt5 import QtCore, QtWidgets, QtGui
from PyQt5.QtCore import pyqtSignal, QRunnable, QThreadPool, QObject
from PyQt5.QtWidgets import (QApplication, QMainWindow, QGridLayout,
                             QWidget, QPushButton, QLineEdit, QStatusBar,
                             QSizePolicy, QLabel, QFileDialog, QMessageBox, QProgressBar)
from pynexusic import NEXUSIC_RESTAPI as NX

import Atlantic_ISO_Drawings as ALT
import ISO_Library_Cleanup as ISO
# Program Specific Modules
import SupportScript as SS

'''To build and create EXE run the following command:
Run BUILD_NEXUSIC_Layers_Importer.ps1

The following instruction is for manual build if needed
pyinstaller --onefile --console NEXUSIC_Layers_Importer.py --version-file app_version_info.py

or this command for specific python version:
<path to python script folder>pyinstaller --onefile --console NEXUSIC_Layers_Importer.py --version-file app_version_info.py

To get the file_version_info.txt for another EXE, run the following command:
pyi-grab_version "exe path"
'''

class RunImport(QObject):
    status_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(int)
    pdfBtn_enable_signal = pyqtSignal(bool)
    pdfFilesBtn_enable_signal = pyqtSignal(bool)
    createScriptBtn_enable_signal = pyqtSignal(bool)
    renameFilesBtn_enable_signal = pyqtSignal(bool)
    assetCheckBtn_enable_signal = pyqtSignal(bool)
    getDuplicateLibBtn_enable_signal = pyqtSignal(bool)
    updateLibBtn_enable_signal = pyqtSignal(bool)
    trigger_error = pyqtSignal(str)
    check_btn_state_signal = pyqtSignal()
    trigger_done = pyqtSignal()

    def __init__(self, mainwindow, parent=None):
        super().__init__()

        self.mainwindow = mainwindow
        self.getMainData()
        self.status = 'Idle'
        self.progress = 0

    ########################################################################################################
    def getMainData(self):
        self.icweb = self.mainwindow.icweb.text()
        self.username = self.mainwindow.userName.text()
        self.password = self.mainwindow.password.text()
        self.pdfInputFolder = self.mainwindow.pdfInputFolder.text()
        self.dwgInputFolder = self.mainwindow.dwgInputFolder.text()
        self.autocadTextFile = self.mainwindow.autocadTextFile.text()
        self.libType = self.mainwindow.libType.text()
        self.libName = self.mainwindow.libName.text()
        self.widthTolerance = float(self.mainwindow.widthTolerance.text())
        self.heightTolerance = float(self.mainwindow.heightTolerance.text())
        self.buttonClicked = str(self.mainwindow.buttonClicked)

    ########################################################################################################
    def rename_pdfs(self, rootFolder):
        for current_dir, subdirs, files in os.walk(rootFolder):
            for i in range(0, len(files)):
                # Progress bar
                msg = 'Renaming files... '
                SS.pushstatusandprogress(self, msg, i + 1, len(files))

                if not files[i].endswith('.pdf'):
                    continue

                src = os.path.join(current_dir, files[i])
                dst = os.path.join(current_dir, files[i].replace('-Model', ''))
                os.rename(src, dst)

    ########################################################################################################
    def create_autocad_script(self, rootFolder):
        result = open('zoom_extent.scr', 'w')
        for current_dir, subdirs, files in os.walk(rootFolder):
            for i in range(0, len(files)):
                # Progress bar
                msg = 'Creating Autocad script... '
                SS.pushstatusandprogress(self, msg, i + 1, len(files))

                if not files[i].endswith('.dwg'):
                    continue

                filename = os.path.join(current_dir, files[i])
                result.write('_open "' + filename + '"' + '\n')
                result.write('_zoom extents' + '\n')
                result.write('_qsave' + '\n')
                result.write('_close' + '\n')

        result.close()

    ########################################################################################################################
    def app_assets_exist(self, nexus_baseURI, nexus_username, nexus_password, inputFile):
        # Generate output file path
        outputFile = inputFile.split('.')
        outputFile[len(outputFile) - 2] += '_processed'
        tempPath = ''
        for i, x in enumerate(outputFile):
            tempPath += x
            if i < len(outputFile) - 1:
                tempPath += '.'
            else:
                if x == 'xls':
                    tempPath += 'x'
        outputFile = tempPath

        # Reading inputFile
        inputDF = pd.read_excel(inputFile)
        numRows = len(inputDF.index)
        inputDF['Working'] = [''] * numRows
        inputDF['Error'] = [''] * numRows
        inputDF['Error Message'] = [''] * numRows
        inputDF['Asset Location'] = [''] * numRows
        inputDF['Parent Location'] = [''] * numRows

        try:
            # Loop on excel records
            for excel_index, excel_row in inputDF.iterrows():
                # Progress bar
                print('########################################################################')
                msg = 'Processing excel record... ' + str(excel_index + 1) + ' of ' + str(numRows)
                print(msg)
                SS.pushstatusandprogress(self, msg, excel_index + 1, numRows)

                # Skip empty value or layer cells
                if (excel_row['Value'] == '') or (excel_row['Layer'] == ''):
                    continue

                # Update current record
                inputDF['Working'][excel_index] = 1
                # inputDF.to_excel(outputFile, index=False)

                # Get parent asset name
                assetParent = ALT.check_piping_patterns(excel_row['Layer'])

                # Get Asset name
                if excel_row['Value'].startswith('P.S.'):
                    assetName = excel_row['Value'].replace('P.S.', 'PS')
                elif excel_row['Value'].startswith('P.S'):
                    assetName = excel_row['Value'].replace('P.S', 'PS')
                else:
                    assetName = excel_row['Value']

                # Authenticating with NEXUS IC
                # NX_REST = NX.NEXUSIC_REST(nexus_baseURI, authentication_type='BASIC',
                #                           username=nexus_username, password=nexus_password, max_attempts=2,
                #                           verbose=False)
                NX_REST = NX.NEXUSIC_REST(nexus_baseURI, authentication_type='APIKEY',
                                          api_key=nexus_password, max_attempts=2,
                                          verbose=False)

                # Getting parent component id based on Layer name
                print('Getting parent component id based on Layer name')
                x_filter = {'operator': 'and',
                            'where': [{'field': 'Name', 'value': assetParent}]}

                x_filter = json.dumps(x_filter)
                result, result_code = NX_REST.getTable('Component', xFilter=x_filter)

                # Check if parent asset exist in NEXUS IC
                print('Check if parent asset exist in NEXUS IC')
                if result['totalRows'] == 0:
                    inputDF['Working'][excel_index] = ''
                    inputDF['Error'][excel_index] = 1.0
                    inputDF['Error Message'][excel_index] = 'Parent asset was not found in NEXUS IC'
                    # inputDF.to_excel(outputFile, index=False)
                    continue
                elif result['totalRows'] > 1:
                    inputDF['Working'][excel_index] = ''
                    inputDF['Error'][excel_index] = 1.0
                    inputDF['Error Message'][excel_index] = 'Parent asset has more than one component in NEXUS IC'
                    # inputDF.to_excel(outputFile, index=False)
                    continue

                assetParentID = result['rows'][0]['Component_ID']

                # Getting parent VN_ID based on component_ID
                x_filter = {'operator': 'and',
                            'where': [{'field': 'Component_ID', 'value': assetParentID},
                                      {'field': 'Comp_View.Name', 'value': 'Default View'}]}

                x_filter = json.dumps(x_filter)
                result, result_code = NX_REST.getTable('View_Node', xFilter=x_filter)
                inputDF['Parent Location'][excel_index] = result['rows'][0]['Full_Location']

                # Get CML asset types IDs
                assetTypes = ['External CML', 'Internal CML']

                # Get CMLs for selected parent asset
                print('Get CMLs for selected parent asset')
                result, result_code = NX_REST.getAssetChildren(result['rows'][0]['VN_ID'],
                                                               assetView='Default View',
                                                               assetTypes=assetTypes)
                # Check if parent asset has children
                if result['totalRows'] == 0:
                    inputDF['Working'][excel_index] = ''
                    inputDF['Error'][excel_index] = 1.0
                    inputDF['Error Message'][excel_index] = 'Parent asset does not have children in NEXUS'
                    # inputDF.to_excel(outputFile, index=False)
                    continue

                children = result['rows']
                foundChildren = []
                print('Checking CML against text value')
                for child in children:
                    if assetName == child['Name']:
                        foundChildren.append(child['Full_Location'])

                # Check if child asset exist in NEXUS IC
                if len(foundChildren) == 0:
                    inputDF['Working'][excel_index] = ''
                    inputDF['Error'][excel_index] = 1.0
                    inputDF['Error Message'][excel_index] = 'Asset was not found in NEXUS IC'
                    # inputDF.to_excel(outputFile, index=False)
                    continue
                elif len(foundChildren) > 1:
                    inputDF['Working'][excel_index] = ''
                    inputDF['Error'][excel_index] = 1.0
                    inputDF['Error Message'][excel_index] = 'Asset has more than one component in NEXUS IC'
                    # inputDF.to_excel(outputFile, index=False)
                    continue

                inputDF['Asset Location'][excel_index] = foundChildren[0]
                inputDF['Working'][excel_index] = ''
                # inputDF.to_excel(outputFile, index=False)
        except Exception as ex:
            self.trigger_error.emit('Problem while processing' + '\n\n' + str(ex))
            # inputDF.to_excel(outputFile, index=False)
        finally:
            inputDF.to_excel(outputFile, index=False)

    ########################################################################################################
    def run(self):
        ########## Disable import button until process is complete ##########
        self.pdfBtn_enable_signal.emit(False)
        self.pdfFilesBtn_enable_signal.emit(False)
        self.createScriptBtn_enable_signal.emit(False)
        self.renameFilesBtn_enable_signal.emit(False)
        self.assetCheckBtn_enable_signal.emit(False)
        self.getDuplicateLibBtn_enable_signal.emit(False)
        self.updateLibBtn_enable_signal.emit(False)

        ########## Get main window data ##########
        self.getMainData()

        ########## Start processing ##########
        try:
            if self.buttonClicked == 'PDF Import Layers':
                ########## Run insert layers ##########
                ALT.app_insert_layers(self, self.icweb, self.username, self.password, self.pdfInputFolder,
                                      widthTolerance=self.widthTolerance, heightTolerance=self.heightTolerance)
            elif self.buttonClicked == 'PDF Import Files':
                ########## Run insert library files ##########
                ALT.app_insert_library(self, self.icweb, self.username, self.password, self.pdfInputFolder)
            elif self.buttonClicked == 'Rename PDFs':
                ########## Rename PDF fiels to remove -model ##########
                self.rename_pdfs(self.pdfInputFolder)
            elif self.buttonClicked == 'Create Autocad Script':
                ########## Create zoom extent Autocad script ##########
                self.create_autocad_script(self.dwgInputFolder)
            elif self.buttonClicked == 'Asset Check':
                ########## Run asset check in NEXUS IC ##########
                self.app_assets_exist(self.icweb, self.username, self.password, self.autocadTextFile)
            elif self.buttonClicked == 'Get duplicate library':
                ########## Run Get duplicate library function ##########
                if self.libName == '':
                    self.libName = None

                ISO.get_duplicate_library(self.icweb, self.username, self.password,
                                          self.libType, 'NEXUS Library Items.xlsx',
                                          lib_name=self.libName, scr_caller=self)
            elif self.buttonClicked == 'Update library items':
                ########## Run update library items function ##########
                ISO.update_library(self.icweb, self.username, self.password,
                                   'NEXUS Library Items.xlsx', scr_caller=self)
        except Exception as ex:
            self.trigger_error.emit('Problem while processing' + '\n\n' + str(ex))
            # SS.pushstatusandprogress(self, 'Problem while processing', 100, 100)
            self.check_btn_state_signal.emit()
            return

        ########## End of process ##########
        self.check_btn_state_signal.emit()
        self.trigger_done.emit()

########################################################################################################
class RunnableTask(QRunnable):
    def __init__(self, mainwindow, task):
        super().__init__()

        self.mainwindow = mainwindow
        self.task = task

    def run(self):
        self.task.run()

########################################################################################################
class MainWindow(QMainWindow):
    def __init__(self, win_title='NEXUS IC Layers Importer', parent=None):
        # Initialize QMainWindow
        QMainWindow.__init__(self, None, QtCore.Qt.WindowStaysOnTopHint)

        # Set window title
        self.setWindowTitle(win_title)

        ## TODO: Not working find solution
        self.setSizePolicy(QSizePolicy(QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed))

        # Add status bar
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)

        # Add status labels
        status_lbl = QLabel('Status: ')
        self.statusBar.addWidget(status_lbl)

        self.currentstatus = QLabel('Idle')
        self.statusBar.addWidget(self.currentstatus)

        # Add progress bar
        self.progressbar = QProgressBar()
        self.progressbar.setMaximum(100)
        self.statusBar.addWidget(self.progressbar)
        self.progressbar.setVisible(False)

        # Set main widget
        self.centralWidget = QWidget(self)
        self.setCentralWidget(self.centralWidget)

        # Set main grid layout
        self.gridLayout = QGridLayout(self)
        self.centralWidget.setLayout(self.gridLayout)

        # Adding controls
        self.currentXGrid = 0

        # Adding button clicked variable
        self.buttonClicked = None

        _ = self.add_lbl('IC-Web URL:', self.currentXGrid, 0)
        self.icweb = self.readAppSettingsXML(self.currentXGrid, 1)
        self.currentXGrid += 1

        self.userNameLBL = self.add_lbl('Username:', self.currentXGrid, 0)
        self.userName = self.add_txb(self.currentXGrid, 1)
        self.userName.textChanged.connect(self.check_importbtn_enablestate)
        self.currentXGrid += 1

        self.passwordLBL = self.add_lbl('Password:', self.currentXGrid, 0)
        self.password = self.add_txb(self.currentXGrid, 1)
        self.password.setEchoMode(QLineEdit.Password)
        self.password.textChanged.connect(self.check_importbtn_enablestate)
        self.currentXGrid += 1

        self.dwgInputFolder = self.add_input_controls('Autocad drawings folder: ', self.currentXGrid,
                                                      True, '...', 'dwgInputFolder')
        self.dwgInputFolder.setReadOnly(True)
        self.currentXGrid += 1

        self.create_zoom_extent_script_btn = self.add_import_btn('Create Autocad Script', self.currentXGrid, 0)
        self.currentXGrid += 1

        self.pdfInputFolder = self.add_input_controls('PDF drawings folder: ', self.currentXGrid,
                                                      True, '...', 'pdfInputFolder')
        self.pdfInputFolder.setReadOnly(True)
        self.currentXGrid += 1

        self.rename_files_btn = self.add_import_btn('Rename PDFs', self.currentXGrid, 0)
        self.currentXGrid += 1

        self.pdfFilesImport_btn = self.add_import_btn('PDF Import Files', self.currentXGrid, 0)
        self.currentXGrid += 1

        self.autocadTextFile = self.add_input_controls('Autocad Text File: ', self.currentXGrid,
                                                      True, '...', 'autocadTextFile')
        self.autocadTextFile.setReadOnly(True)
        self.currentXGrid += 1

        self.run_asset_check_btn = self.add_import_btn('Asset Check', self.currentXGrid, 0)
        self.currentXGrid += 1

        self.libTypeLBL = self.add_lbl('Library type:', self.currentXGrid, 0)
        self.libType = self.add_txb(self.currentXGrid, 1)
        self.libType.setText('Inspection Drawings')
        self.libType.textChanged.connect(self.check_importbtn_enablestate)
        self.currentXGrid += 1

        self.libNameLBL = self.add_lbl('Library name filter:', self.currentXGrid, 0)
        self.libName = self.add_txb(self.currentXGrid, 1)
        self.libName.textChanged.connect(self.check_importbtn_enablestate)
        self.currentXGrid += 1

        self.getDuplicateLib_btn = self.add_import_btn('Get duplicate library', self.currentXGrid, 0)

        self.updateLib_btn = self.add_import_btn('Update library items', self.currentXGrid, 1)
        self.currentXGrid += 1

        self.widthToleranceLBL = self.add_lbl('Width Tolerance:', self.currentXGrid, 0)
        self.widthTolerance = self.add_txb(self.currentXGrid, 1)
        self.widthTolerance.setValidator(QtGui.QDoubleValidator())
        self.widthTolerance.setText('3.5')
        self.widthTolerance.textChanged.connect(self.check_importbtn_enablestate)
        self.currentXGrid += 1

        self.heightToleranceLBL = self.add_lbl('Height Tolerance:', self.currentXGrid, 0)
        self.heightTolerance = self.add_txb(self.currentXGrid, 1)
        self.heightTolerance.setValidator(QtGui.QDoubleValidator())
        self.heightTolerance.setText('2.5')
        self.heightTolerance.textChanged.connect(self.check_importbtn_enablestate)
        self.currentXGrid += 1

        self.pdfImport_btn = self.add_import_btn('PDF Import Layers', self.currentXGrid, 0)
        self.currentXGrid += 1

        self.check_importbtn_enablestate()

        # QObject definition
        self.worker = RunImport(self)
        self.worker.status_signal.connect(self.currentstatus.setText)
        self.worker.progress_signal.connect(self.progressbar.setValue)
        self.worker.pdfBtn_enable_signal.connect(self.pdfImport_btn.setEnabled)
        self.worker.pdfFilesBtn_enable_signal.connect(self.pdfFilesImport_btn.setEnabled)
        self.worker.createScriptBtn_enable_signal.connect(self.create_zoom_extent_script_btn.setEnabled)
        self.worker.renameFilesBtn_enable_signal.connect(self.rename_files_btn.setEnabled)
        self.worker.assetCheckBtn_enable_signal.connect(self.run_asset_check_btn.setEnabled)
        self.worker.getDuplicateLibBtn_enable_signal.connect(self.getDuplicateLib_btn.setEnabled)
        self.worker.updateLibBtn_enable_signal.connect(self.updateLib_btn.setEnabled)
        self.worker.check_btn_state_signal.connect(self.check_importbtn_enablestate)
        self.worker.trigger_done.connect(self.done)
        self.worker.trigger_error.connect(self.showerrorbox)

        # QRunnable definition
        self.runnable = RunnableTask(self, self.worker)

        # QThreadPool definition
        self.theads_pool = QThreadPool.globalInstance()

    ########################################################################################################
    def showerrorbox(self, message):
        error_box = QMessageBox(self)
        error_box.setIcon(QMessageBox.Critical)
        error_box.setWindowTitle('Error')
        error_box.setText(message)
        error_box.setStandardButtons(QMessageBox.Ok)
        error_box.show()

    ########################################################################################################
    def showinformationbox(self, message):
        mess_box = QMessageBox(self)
        mess_box.setIcon(QMessageBox.Information)
        mess_box.setWindowTitle('Information')
        mess_box.setText(message)
        mess_box.setStandardButtons(QMessageBox.Ok)
        mess_box.show()

    ########################################################################################################
    def filedialog_btn_method(self, title, btn_name):
        if btn_name == 'pdfInputFolder':

            result = str(QFileDialog.getExistingDirectory(self, 'Select PDF drawings folder'))


            self.pdfInputFolder.setText(result)
        elif btn_name == 'dwgInputFolder':

            result = str(QFileDialog.getExistingDirectory(self, 'Select Autocad drawings folder'))


            self.dwgInputFolder.setText(result)
        elif btn_name == 'autocadTextFile':
            result, _ = QFileDialog.getOpenFileName(self,
                                                    'QFileDialog.getOpenFileName()', '',
                                                    'XLSX File (*.xlsx);;XLS File (*.xls);;All Files (*)')


            self.autocadTextFile.setText(result)

        self.check_importbtn_enablestate()

    ########################################################################################################
    def add_input_controls(self, labeltitle, grid_XLocation, addbtn, btn_title, btn_func):
        # Adding input label
        input_lbl = QLabel(labeltitle)
        input_lbl.setSizePolicy(QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        self.gridLayout.addWidget(input_lbl, grid_XLocation, 0)

        # Adding input textbox
        input_tb = QLineEdit()
        input_tb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # input_tb.setReadOnly(True)
        self.gridLayout.addWidget(input_tb, grid_XLocation, 1)

        if addbtn:
            # Adding input button
            input_btn = QPushButton(btn_title)
            input_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            input_btn.clicked.connect(partial(self.filedialog_btn_method, btn_title, btn_func))
            self.gridLayout.addWidget(input_btn, grid_XLocation, 2)

        return input_tb

    ########################################################################################################
    def add_lbl(self, labeltitle, grid_XLocation, grid_YLocation):
        # Adding input label
        input_lbl = QLabel(labeltitle)
        input_lbl.setSizePolicy(QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        self.gridLayout.addWidget(input_lbl, grid_XLocation, grid_YLocation)
        return input_lbl

    ########################################################################################################
    def add_txb(self, grid_XLocation, grid_YLocation):
        # Adding input textbox
        input_tb = QLineEdit()
        input_tb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # input_tb.setReadOnly(True)
        self.gridLayout.addWidget(input_tb, grid_XLocation, grid_YLocation)
        return input_tb

    ########################################################################################################
    def add_import_btn(self, labeltitle, grid_XLocation, grid_YLocation):
        # Adding convert button
        import_btn = QPushButton(labeltitle)
        import_btn.setSizePolicy(QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)

        if labeltitle == 'PDF Import Layers':
            import_btn.clicked.connect(self.run_import_layers)
        elif labeltitle == 'PDF Import Files':
            import_btn.clicked.connect(self.run_import_files)
        elif labeltitle == 'Create Autocad Script':
            import_btn.clicked.connect(self.create_zoom_extent_script)
        elif labeltitle == 'Rename PDFs':
            import_btn.clicked.connect(self.rename_files)
        elif labeltitle == 'Asset Check':
            import_btn.clicked.connect(self.run_asset_check)
        elif labeltitle == 'Get duplicate library':
            import_btn.clicked.connect(self.run_getDuplicateLib)
        elif labeltitle == 'Update library items':
            import_btn.clicked.connect(self.run_updateLib)

        self.gridLayout.addWidget(import_btn, grid_XLocation, grid_YLocation, QtCore.Qt.AlignRight)

        return import_btn

    ########################################################################################################
    def check_importbtn_enablestate(self):
        # Check enable status of PDF Import Layers button
        if (self.pdfInputFolder.text() == '') or \
                (self.userName.text() == '') or \
                (self.password.text() == '') or \
                (self.widthTolerance.text() == '') or \
                (self.heightTolerance.text() == ''):
            self.pdfImport_btn.setEnabled(False)
        else:
            self.pdfImport_btn.setEnabled(True)

        # Check enable status of PDF Import Files button
        if (self.pdfInputFolder.text() == '') or \
                (self.userName.text() == '') or \
                (self.password.text() == ''):
            self.pdfFilesImport_btn.setEnabled(False)
        else:
            self.pdfFilesImport_btn.setEnabled(True)

        # Check enable status of Create Autocad Script button
        if (self.dwgInputFolder.text() == ''):
            self.create_zoom_extent_script_btn.setEnabled(False)
        else:
            self.create_zoom_extent_script_btn.setEnabled(True)

        # Check enable status of Rename PDFs button
        if (self.pdfInputFolder.text() == ''):
            self.rename_files_btn.setEnabled(False)
        else:
            self.rename_files_btn.setEnabled(True)

        # Check enable status of Asset Check button
        if (self.autocadTextFile.text() == '') or \
                (self.userName.text() == '') or \
                (self.password.text() == ''):
            self.run_asset_check_btn.setEnabled(False)
        else:
            self.run_asset_check_btn.setEnabled(True)

        # Check enable status of Get duplicate library and Update library items buttons
        if (self.libType.text() == '') or \
                (self.userName.text() == '') or \
                (self.password.text() == ''):
            self.getDuplicateLib_btn.setEnabled(False)
            self.updateLib_btn.setEnabled(False)
        else:
            self.getDuplicateLib_btn.setEnabled(True)
            self.updateLib_btn.setEnabled(True)

    ########################################################################################################
    def readAppSettingsXML(self, grid_XLocation, grid_YLocation, xmlFile ='AppSettings.xml'):
        dirPath = os.path.dirname(__file__)
        parentDir = os.path.dirname(dirPath)

        if os.path.isfile(xmlFile):
            tree = xml.parse(xmlFile)
        elif os.path.isfile(os.path.join(parentDir, xmlFile)):
            tree = xml.parse(os.path.join(parentDir, xmlFile))
        else:
            self.showinformationbox("AppSettings.xml file doesn't exist")
            return self.add_txb(grid_XLocation, grid_YLocation)

        root = tree.getroot()

        # for index, child in enumerate(root.getchildren()):
        for index, child in enumerate(root.iter()):
            if root[index].tag != 'ICWEB':
                continue
            return self.add_lbl(root[index].text, grid_XLocation, grid_YLocation)

    ########################################################################################################
    def readFilterXML(self, xmlFile = 'defaultsettings.xml'):
        try:
            if os.path.isfile(xmlFile):
                tree = xml.parse(xmlFile)
            else:
                return

            root = tree.getroot()
            self.filterXML.setText(xmlFile)

            for child in root:
                self.userName.setText(child.attrib['dbUsername'])
                self.password.setText(child.attrib['dbPassword'])
                self.layerPrefix.setText(child.attrib['layerPrefix'])
                self.hierarchySTLevel.setText(child.attrib['hieararchyStartLevel'])
                self.startAsset.setText(child.attrib['startAsset'])

                if child.attrib['authentication'] == 'SQL':
                    self.auth_cb.setCurrentText('SQL Authentication')
                else:
                    self.auth_cb.setCurrentText('Windows Authentication')

                if child.attrib['selectAsset'] == 'True':
                    self.selectAsset_chb.setChecked(True)
                else:
                    self.selectAsset_chb.setChecked(False)
        except Exception as ex:
            self.showerrorbox('Problem opening or reading filter XML file\n\n' + str(ex))

    ########################################################################################################
    def done(self):
        self.currentstatus.setText('Import Completed Successfully!')

        # Information message
        self.showinformationbox(self.currentstatus.text())

    ########################################################################################################
    def run_import_layers(self):
        self.progressbar.setValue(0)
        self.progressbar.setVisible(True)
        self.buttonClicked = 'PDF Import Layers'
        self.runnable = RunnableTask(self, self.worker)
        self.theads_pool.start(self.runnable)

    ########################################################################################################
    def run_import_files(self):
        self.progressbar.setValue(0)
        self.progressbar.setVisible(True)
        self.buttonClicked = 'PDF Import Files'
        self.runnable = RunnableTask(self, self.worker)
        self.theads_pool.start(self.runnable)

    ########################################################################################################
    def create_zoom_extent_script(self):
        self.progressbar.setValue(0)
        self.progressbar.setVisible(True)
        self.buttonClicked = 'Create Autocad Script'
        self.runnable = RunnableTask(self, self.worker)
        self.theads_pool.start(self.runnable)

    ########################################################################################################
    def rename_files(self):
        self.progressbar.setValue(0)
        self.progressbar.setVisible(True)
        self.buttonClicked = 'Rename PDFs'
        self.runnable = RunnableTask(self, self.worker)
        self.theads_pool.start(self.runnable)

    ########################################################################################################
    def run_asset_check(self):
        self.progressbar.setValue(0)
        self.progressbar.setVisible(True)
        self.buttonClicked = 'Asset Check'
        self.runnable = RunnableTask(self, self.worker)
        self.theads_pool.start(self.runnable)

    ########################################################################################################
    def run_getDuplicateLib(self):
        self.progressbar.setValue(0)
        self.progressbar.setVisible(True)
        self.buttonClicked = 'Get duplicate library'
        self.runnable = RunnableTask(self, self.worker)
        self.theads_pool.start(self.runnable)

    ########################################################################################################
    def run_updateLib(self):
        self.progressbar.setValue(0)
        self.progressbar.setVisible(True)
        self.buttonClicked = 'Update library items'
        self.runnable = RunnableTask(self, self.worker)
        self.theads_pool.start(self.runnable)

########################################################################################################
def main():
    # Version
    appVersion = '1.3.1'

    # Set the application with system arguments
    app = QApplication(sys.argv)
    app.setApplicationName('NEXUS IC Layers Importer')
    mainwin = MainWindow(win_title='NEXUS IC Layers Importer ' + appVersion)
    mainwin.show()
    sys.exit(app.exec_())

########################################################################################################
# Start program
if __name__ == "__main__":
    main()
