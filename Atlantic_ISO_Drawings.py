import sys, os, datetime, json, math, re
import pandas as pd
from pynexusic import NEXUSIC_RESTAPI as NX

import Minecart_overrides as mc
import SupportScript as SS

SCRIPT_VERSION = '1.3.1'

################### Transformation and resolution ###############################
def applyRes(coord, page_dim, PDF_DPI, Screen_DPI):
    if coord < 0:
        coord += page_dim
    elif coord > page_dim:
        coord -= page_dim

    coord /= PDF_DPI
    coord *= Screen_DPI

    return coord

def applyRotation(x, y, rotation):
    rad = math.radians(rotation)
    cos = math.cos(rad)
    sin = math.sin(rad)

    # Apply rotation to x coordinate
    x_ = (x * cos) - (y * sin)

    # Apply rotation to y coordinate
    y_ = (x * sin) - (y * cos)

    return x_, y_

def applyResAndRot(x, y, page_w, page_h, rotation, PDF_DPI, Screen_DPI):
    rad = math.radians(rotation)
    cos = math.cos(rad)
    sin = math.sin(rad)

    # Apply rotation to x coordinate
    x_, y_ = applyRotation(x, y, rotation)
    x_ = applyRes(x_, page_w, PDF_DPI, Screen_DPI)
    y_ = applyRes(y_, page_h, PDF_DPI, Screen_DPI)

    return x_, y_

########################################################################################################################
def is_integer(n):
    try:
        int(n)
        return True
    except ValueError:
        return False

########################################################################################################################
def is_float(n):
    try:
        float(n)
        return True
    except ValueError:
        return False

########################################################################################################################
def progressBar(name, value, endvalue, bar_length=50, width=20):
    percent = float(value) / endvalue
    arrow = '-' * int(round(percent * bar_length) - 1) + '>'
    spaces = ' ' * (bar_length - len(arrow))
    print("\r{0: <{1}} : [{2}]{3}%    ".format(name, width, arrow + spaces, int(round(percent * 100))), end='')

########################################################################################################################
def piping_text_correction(span_text, start=True):
    period_index = span_text.find('.')
    dash_index = span_text.find('-')
    slash_index = span_text.find('/')
    space_index = span_text.find(' ')

    if period_index == 0:
        span_text = '0' + span_text

    if len(span_text) == 1:
        if start:
            span_text = '0' + span_text
        else:
            span_text = str(float(span_text))

    if slash_index > 0:
        numerator = span_text[slash_index - 1]
        denominator = span_text[slash_index + 1]
        fraction = float(numerator) / float(denominator)

        if dash_index > 0:
            fraction = float(span_text.split('-')[0]) + fraction

        if space_index > 0:
            fraction = float(span_text.split(' ')[0]) + fraction

        span_text = span_text.replace(span_text[max(min(slash_index - 1, dash_index - 1, 0), 0):
                                                max(slash_index + 3, dash_index + 3)], str(fraction))
    elif dash_index > 0:
        if space_index > 0 and dash_index > space_index:
            numerator = span_text[dash_index - 1]
            denominator = span_text[dash_index + 1]
            fraction = float(numerator) / float(denominator)
            fraction = float(span_text.split(' ')[0]) + fraction
        elif '.' in span_text.split('-')[1]:
            fraction = span_text.split('-')[1].split('.')[1]
            fraction = span_text.split('-')[0] + '.' + fraction
        elif '.' in span_text.split('-')[0]:
            numerator = span_text.split('-')[0].split('.')[1]
            denominator = span_text.split('-')[1]
            fraction = float(numerator) / float(denominator)
            fraction = float(span_text.split('-')[0].split('.')[0]) + fraction
        else:
            if len(span_text.split('-')) == 2:
                if len(span_text.split('-')[1]) > 1:
                    numerator = span_text.split('-')[1][0]
                    denominator = span_text.split('-')[1][1]
                    fraction = float(numerator) / float(denominator)
                    fraction = float(span_text.split('-')[0]) + fraction
                else:
                    numerator = span_text.split('-')[0]
                    denominator = span_text.split('-')[1]
                    fraction = float(numerator) / float(denominator)
            else:
                numerator = span_text.split('-')[1]
                denominator = span_text.split('-')[2]
                fraction = float(numerator) / float(denominator)
                fraction = float(span_text.split('-')[0]) + fraction

        span_text = span_text.replace(span_text[min(dash_index - 1, 0): min(dash_index + 4, len(span_text))], str(fraction))

    # 1.5 format case check
    if start:
        special_case = re.search('^' + '(\d{2}|\d{1}).(\d{2}|\d{1})', span_text)
        if special_case and span_text[0] != '0':
            span_text = '0' + span_text

    return span_text

########################################################################################################################
def check_piping_patterns(text):
    text = text.replace("''", '"')   # Replace '' with "
    text = text.replace("\\", '/')   # Replace \ with /
    text = text.strip()    # Remove leading and trailing space

    if '_' in text:
        text = text.split('_')[0]

    result_text = text

    if ',' in text:
        return result_text

    diameter_pattern_idx = 0
    diameter_patterns = ['(\d{2}|\d{1}) (\d)-(\d)',          # 1 1-2 or 24 1-2
                         '(\d{2}|\d{1}).(\d)-(\d)',          # 5.1-2 or 12.1-2
                         '(\d{2}|\d{1})-(\d)-(\d)',          # 1-1-2 or 24-1-2
                         '(\d{2}|\d{1})-(\d)/(\d)',          # 1-1/2 or 24-1/2
                         '(\d{2}|\d{1}) (\d)/(\d)',          # 1 1/2 or 24 1/2
                         '(\d)/(\d)',                        # 1/2
                         '(\d{2}|\d{1})-(\d).(\d)',          # 4-1.5 or 24-1.5
                         '(\d{2}|\d{1})-(\d{2})',            # 4-12 or 24-12
                         '0.(\d{2}|\d{1})',                  # 0.5 or 0.75
                         '(\d{2}|\d{1}).(\d{2}|\d{1})',      # 1.5 or 1.75
                         '.(\d{2}|\d{1})',                   # .5 or .75
                         '(\d\d)',                           # 24
                        '(\d)',                              # 2
                        ]

    start_quotes_idx = 0
    end_quotes_idx = 0
    double_quotes = ['"', '']

    system_patterns_idx = 0
    system_patterns = ['-(\w{3}|\w{2}|\w{1})']       # -WBD or -HC or -V
    lineNo_patterns_idx = 0
    lineNo_patterns = ['-(\d{7}|\d{6}|\d{5})(\w{2}|\w{1})',       # -2169113A or -212035A or -12035A or -2169113AA or -212035AA or -12035AA
                       '-(\d{7}|\d{6}|\d{5})']                    # -2169113 or -212035 or -12035
    material_patterns_idx = 0
    material_patterns = ['-(\w{3}|\w{2}|\w{1})']           # -B2A or -F0 or -V
    insulation_patterns_idx = 0
    insulation_patterns = ['-(\w{3}|\w{2}|\w{1})']   # -CNB or -NI or -C
    insul_thick_patterns_idx = 0
    insul_thick_patterns = ['-(\d{2}|\d{1}) (\d)-(\d)',         # -1 1-2 or -24 1-2
                            '-(\d{2}|\d{1}).(\d)-(\d)',         # -5.1-2 or -12.1-2
                            '-(\d{2}|\d{1})-(\d)-(\d)',         # -1-1-2 or -24-1-2
                            '-(\d{2}|\d{1})-(\d)/(\d)',         # -1-1/2 or -24-1/2
                            '-(\d{2}|\d{1}) (\d)/(\d)',         # -1 1/2 or -24 1/2
                            '-(\d)/(\d)',                       # -1/2
                            '-(\d{2}|\d{1})-(\d).(\d)',         # -4-1.5 or -24-1.5
                            '-(\d{2}|\d{1})-(\d{2})',           # -4-12 or -24-12
                            '-0.(\d{2}|\d{1})',                 # -0.5 or -0.75
                            '-(\d{2}|\d{1}).(\d{2}|\d{1})',     # -1.5 or -1.75
                            '-.(\d{2}|\d{1})',                  # -.5 or -.75
                            '-(\d\d)',                          # -24
                            '-(\d)',                            # -2
                            '',                                 # No thickness
                            ]

    check_patterns = True
    check_diameter_pattern = True
    check_start_quotes = True
    check_system_patterns = True
    check_lineNo_patterns = True
    check_material_patterns = True
    check_insulation_patterns = True
    check_insul_thick_patterns = True
    check_end_quotes = True
    while check_patterns:
        if diameter_pattern_idx >= len(diameter_patterns):
            check_patterns = False
            continue

        if start_quotes_idx >= len(double_quotes):
            check_patterns = False
            continue

        if system_patterns_idx >= len(system_patterns):
            check_patterns = False
            continue

        if lineNo_patterns_idx >= len(lineNo_patterns):
            check_patterns = False
            continue

        if material_patterns_idx >= len(material_patterns):
            check_patterns = False
            continue

        if insulation_patterns_idx >= len(insulation_patterns):
            check_patterns = False
            continue

        if insul_thick_patterns_idx >= len(insul_thick_patterns):
            check_patterns = False
            continue

        if end_quotes_idx >= len(double_quotes):
            check_patterns = False
            continue

        diameter_pattern = diameter_patterns[diameter_pattern_idx]
        start_quote = double_quotes[start_quotes_idx]
        system_pattern = system_patterns[system_patterns_idx]
        lineNo_pattern = lineNo_patterns[lineNo_patterns_idx]
        material_pattern = material_patterns[material_patterns_idx]
        insulation_pattern = insulation_patterns[insulation_patterns_idx]
        insul_thick_pattern = insul_thick_patterns[insul_thick_patterns_idx]
        end_quote = double_quotes[end_quotes_idx]


        piping_pattern = diameter_pattern
        if check_diameter_pattern and not re.search('^' + piping_pattern, text):
            diameter_pattern_idx += 1
            continue
        else:
            check_diameter_pattern = False

        piping_pattern += start_quote
        if check_start_quotes and not re.search('^' + piping_pattern, text):
            start_quotes_idx += 1
            continue
        else:
            check_start_quotes = False

        piping_pattern += system_pattern
        if check_system_patterns and not re.search('^' + piping_pattern, text):
            system_patterns_idx += 1
            continue
        else:
            check_system_patterns = False

        piping_pattern += lineNo_pattern
        if check_lineNo_patterns and not re.search('^' + piping_pattern, text):
            lineNo_patterns_idx += 1
            continue
        else:
            check_lineNo_patterns = False

        piping_pattern += material_pattern
        if check_material_patterns and not re.search('^' + piping_pattern, text):
            material_patterns_idx += 1
            continue
        else:
            check_material_patterns = False

        piping_pattern += insulation_pattern
        if check_insulation_patterns and not re.search('^' + piping_pattern, text):
            insulation_patterns_idx += 1
            continue
        else:
            check_insulation_patterns = False

        piping_pattern += insul_thick_pattern
        if check_insul_thick_patterns and not re.search('^' + piping_pattern, text):
            insul_thick_patterns_idx += 1
            continue
        else:
            check_insul_thick_patterns = False

        piping_pattern += end_quote
        if check_end_quotes and not re.search('^' + piping_pattern, text):
            end_quotes_idx += 1
            continue
        else:
            check_end_quotes = False

        # piping_pattern = diameter_pattern + start_quote + \
        #                  system_pattern + lineNo_pattern + material_pattern + insulation_pattern + \
        #                  insul_thick_pattern + end_quote

        # Diameter text checks and replacements
        diameter_span = re.search('^' + diameter_pattern, text).span()
        diameter_span_text = text[diameter_span[0]: diameter_span[1]]
        diamaeter_span_text_org = diameter_span_text
        diameter_span_text = piping_text_correction(diameter_span_text, start=True)

        # Start quote text checks and replacements
        if start_quote == '':
            diameter_span_text += '"'

        result_text = text.replace(diamaeter_span_text_org, diameter_span_text, 1)

        # Insulation thickness text checks and replacement
        if not insul_thick_pattern == '':
            insul_thick_span = re.search('^' + diameter_pattern + start_quote +
                                         system_pattern + lineNo_pattern +
                                         material_pattern + insulation_pattern, text).span()

            if end_quote == '':
                insul_thick_span = text[insul_thick_span[1]: len(text)]
            else:
                insul_thick_span = text[insul_thick_span[1]: len(text) - 1]

            insul_thick_span_org = insul_thick_span
            insul_thick_span = '-' + piping_text_correction(insul_thick_span[1:len(insul_thick_span)], start=False)

            # End quote text checks and replacements
            # if (end_quote == '') and (not insul_thick_pattern == ''):
            insul_thick_span += '"'

            # result_text = result_text.replace(insul_thick_span_org, insul_thick_span, 1)
            result_text = result_text.rsplit(insul_thick_span_org, 1)[0] + insul_thick_span

        return result_text

    return result_text

########################################################################################################################
def create_file_index(rootFolder, outputFileName):
    recordsList = []
    fileID = 1
    for current_dir, subdirs, files in os.walk(rootFolder):
        for i in range(0, len(files)):
            # Progress bar
            msg = 'Counting files: ' + files[i]
            progressBar(msg, i + 1, len(files), bar_length=20, width=10)

            record = {'Folder': current_dir.replace(rootFolder, ''),
                      'Filename': files[i],
                      'ID': fileID,
                      'Number of External CMLs': None,
                      'Number of Internal CMLs': None,
                      'Existing Layers': None,
                      'Created Layers': None,
                      'Existing Connections': None,
                      'Created Connections': None,
                      'Processed': None,
                      'Skip': None,
                      'Working': None,
                      'Error': None,
                      'Error Message': None}
            recordsList.append(record)
            fileID += 1

    result_df = pd.DataFrame(recordsList)
    outputPath = os.path.join(rootFolder, outputFileName)
    result_df.to_excel(outputPath, index=False)

########################################################################################################################
def count_files(fileIndexDF):
    num_files = 0

    # Loop on drawings
    for excel_index, excel_row in fileIndexDF.iterrows():
        # Skip drawing if not PDF
        if not excel_row['Filename'].endswith('.pdf'):
            continue

        # Skip processed drawings
        if excel_row['Processed'] == 1.0:
            continue

        # Skip processed drawings
        if excel_row['Skip'] == 1.0:
            continue

        # Skip errored drawings
        if excel_row['Error'] == 1.0:
            continue

        num_files += 1

    return num_files

########################################################################################################################
def check_equipment_layername_filename(fileIndexPath, folderPath, outputFile, outputfolderPath):
    errors = []
    processed_file_index = []
    excluded_layers = ['0', 'BLOCK TABLE', 'C.O.D', 'DEFAULT', 'Inspection Consideration(s)',
                       'Line Dimensions', 'Lines Dimensions', 'line dimensions', 'LINE DIMENSIONS',
                       'Line(s) and ID(s)', 'InspectionConsideration(s)', 'BLOCKTABLE',
                       'Inspection Consideration', 'LineDimensions', 'LINE AND ID']

    # Reading File Index.xlsx
    fileIndexDF = pd.read_excel(fileIndexPath)

    # Count files to be processed
    num_files = count_files(fileIndexDF)
    file_counter = 0

    # Loop on drawings
    for excel_index, excel_row in fileIndexDF.iterrows():
        # Skip drawing if not PDF
        if not excel_row['Filename'].endswith('.pdf'):
            continue

        # Skip processed drawings
        if excel_row['Processed'] == 1.0:
            continue

        # Skip processed drawings
        if excel_row['Skip'] == 1.0:
            continue

        # Skip errored drawings
        if excel_row['Error'] == 1.0:
            continue

        file_counter += 1
        layers = []
        print('########################################################################')
        print('Processing drawing... ' + str(file_counter) + ' of ' + str(num_files))

        fileIndexDF['Working'][excel_index] = 1.0
        fileIndexDF.to_excel(outputFile, index=False)

        # Reading drawing file
        drawingPath = os.path.join(folderPath, excel_row['Folder'], excel_row['Filename'])
        if os.path.exists(drawingPath):
            doc = mc.mc_Document(open(drawingPath, 'rb'))
        else:
            fileIndexDF['Error'][excel_index] = 1.0
            fileIndexDF['Working'][excel_index] = ''
            fileIndexDF['Error Message'][excel_index] = 'Drawing was not found in folder'
            print('Drawing was not found in folder')
            fileIndexDF.to_excel(outputFile, index=False)
            continue

        # Loop on pages
        for page_index, page in enumerate(doc.iter_pages()):
            print('Processing page... ' + str(page_index + 1))

            # Loop on text
            for let_index, lettering in enumerate(page.letterings):
                # print('Processing text... ' + str(let_index + 1) + ' of ' + str(len(page.letterings)))

                # Check if layer OCG is in the exclude list
                if lettering.ocg in excluded_layers:
                    continue

                # Correct piping lettering OCG to match asset parent name in NEXUS
                if 'EQUIPMENT' in excel_row['Folder']:
                    if not(lettering.ocg in layers):
                        layers.append(lettering.ocg)
                else:
                    continue

            # Check layer name against filename
            for layer in layers:
                filename = excel_row['Filename'].split('.')
                if not (layer == filename[0]):
                    fileIndexDF['Error'][excel_index] = 1.0
                    fileIndexDF['Working'][excel_index] = ''
                    fileIndexDF['Error Message'][excel_index] = 'Layer name has different name from filename'
                    errors.append({'Filename': excel_row['Filename'],
                                   'Asset name': '',
                                   'Layer name': layer,
                                   'Error': 'Layer name has different name from filename'})
                    print('Layer name has different name from filename')
                    fileIndexDF.to_excel(outputFile, index=False)

        # Saving the errors to an excel file
        if len(errors) != 0:
            result_df = pd.DataFrame(errors)
            errorPath = os.path.join(outputfolderPath, 'Drawings with layer name different from filename.xlsx')
            result_df.to_excel(errorPath, index=False)

        # Updating File index excel file
        fileIndexDF['Working'][excel_index] = ''
        fileIndexDF['Processed'][excel_index] = 1.0
        fileIndexDF.to_excel(outputFile, index=False)

########################################################################################################################
## Depreciated function
def insert_layers(fileIndexPath, folderPath, outputFile, outputfolderPath,
                  nexus_baseURI, nexus_APIKey, processPage=True,
                  widthTolerance=3.5, heightTolerance=2.5):
    layers = []
    errors = []
    processed_file_index = []
    excluded_layers = ['0', 'C.O.D', 'DEFAULT', 'Inspection Consideration(s)',
                       'Line Dimensions', 'Lines Dimensions', 'line dimensions', 'LINE DIMENSIONS',
                       'Line(s) and ID(s)', 'InspectionConsideration(s)',
                       'Inspection Consideration', 'LineDimensions', 'LINE AND ID']

    drawing_legend_layers = ['BLOCK TABLE', 'BLOCKTABLE']

    # Reading File Index.xlsx
    fileIndexDF = pd.read_excel(fileIndexPath)

    # Count files to be processed
    num_files = count_files(fileIndexDF)
    file_counter = 0

    # Loop on drawings
    for excel_index, excel_row in fileIndexDF.iterrows():
        # Skip drawing if not PDF
        if not excel_row['Filename'].endswith('.pdf'):
            continue

        # Skip processed drawings
        if excel_row['Processed'] == 1.0:
            continue

        # Skip processed drawings
        if excel_row['Skip'] == 1.0:
            continue

        # Skip errored drawings
        if excel_row['Error'] == 1.0:
            continue

        file_counter += 1
        print('########################################################################')
        print('Processing drawing... ' + str(file_counter) + ' of ' + str(num_files))
        parents = []
        numExternalCMLs = 0
        numInternalCMLs = 0
        existingLayers = 0
        createdLayers = 0
        existingConnections = 0
        createdConnections = 0
        fileIndexDF['Created Layers'][excel_index] = createdLayers
        fileIndexDF['Created Connections'][excel_index] = createdConnections
        fileIndexDF['Existing Layers'][excel_index] = existingLayers
        fileIndexDF['Existing Connections'][excel_index] = existingConnections
        fileIndexDF['Number of External CMLs'][excel_index] = numExternalCMLs
        fileIndexDF['Number of Internal CMLs'][excel_index] = numInternalCMLs

        fileIndexDF['Working'][excel_index] = 1.0
        fileIndexDF.to_excel(outputFile, index=False)

        # Authenticating with NEXUS IC
        NX_REST = NX.NEXUSIC_REST(nexus_baseURI, api_key=nexus_APIKey, max_attempts=2, verbose=True)
        NX_REST.verbose = False

        # Getting library id based on drawing name
        x_filter = {'operator': 'and',
                    'where': [{'field': 'Name', 'value': excel_row['Filename'][:-4]}]}

        x_filter = json.dumps(x_filter)
        result, result_code = NX_REST.getTable('Library', xFilter=x_filter)

        # Check if drawing exist in NEXUS IC
        if result['totalRows'] == 0:
            fileIndexDF['Error'][excel_index] = 1.0
            fileIndexDF['Working'][excel_index] = ''
            fileIndexDF['Error Message'][excel_index] = 'Drawing was not found in NEXUS IC'
            print('Drawing was not found in NEXUS IC')
            fileIndexDF.to_excel(outputFile, index=False)
            continue
        elif result['totalRows'] > 1:
            fileIndexDF['Error'][excel_index] = 1.0
            fileIndexDF['Working'][excel_index] = ''
            fileIndexDF['Error Message'][excel_index] = 'Drawing exist more than one time in NEXUS IC'
            print('Drawing exist more than one time in NEXUS IC')
            fileIndexDF.to_excel(outputFile, index=False)
            continue

        libID = result['rows'][0]['Library_ID']

        # Count library connections
        x_filter = {'operator': 'and',
                    'where': [{'field': 'Library.Name', 'value': excel_row['Filename'][:-4]}]}

        x_filter = json.dumps(x_filter)
        result, result_code = NX_REST.getTable('Library_Conn', xFilter=x_filter)
        existingConnections = result['totalRows']
        fileIndexDF['Existing Connections'][excel_index] = existingConnections

        if processPage:
            # Reading drawing file
            drawingPath = os.path.join(folderPath, str(excel_row['Folder']), excel_row['Filename'])
            if os.path.exists(drawingPath):
                doc = mc.mc_Document(open(drawingPath, 'rb'))
            else:
                fileIndexDF['Error'][excel_index] = 1.0
                fileIndexDF['Working'][excel_index] = ''
                fileIndexDF['Error Message'][excel_index] = 'Drawing was not found in folder'
                print('Drawing was not found in folder')
                fileIndexDF.to_excel(outputFile, index=False)
                continue

            # Get PDF DPI
            pdf_dpi = 72 / doc.device.unit
            Screen_DPI = 72

            # Loop on pages
            for page_index, page in enumerate(doc.iter_pages()):
                print('Processing page... ' + str(page_index + 1))
                layersFound = [False] * len(page.letterings)
                error_exception = [False] * len(page.letterings)

                # Loop on text
                for let_index, lettering in enumerate(page.letterings):
                    print('Processing text... ' + str(let_index + 1) + ' of ' + str(len(page.letterings)))
                    isDrawingLegend = False

                    # Check if layer OCG is in the exclude list
                    if lettering.ocg in excluded_layers:
                        layersFound[let_index] = True
                        continue

                    # Check if lettering was found
                    if layersFound[let_index]:
                        continue

                    # Replacing ocg with lettering name for drawing legend
                    if lettering.ocg in drawing_legend_layers:
                        lettering.ocg = lettering
                        isDrawingLegend = True
                        error_exception[let_index] = True

                    # Correct piping lettering OCG to match asset parent name in NEXUS
                    if 'PIPING' in excel_row['Folder']:
                        assetParent = check_piping_patterns(lettering.ocg)

                        # Lettering pipe support exception
                        if lettering.startswith('P.S.'):
                            assetName = lettering.replace('P.S.', 'PS')
                        else:
                            assetName = lettering
                    else:
                        assetParent = lettering.ocg
                        assetName = lettering

                    # Removing spaces from letting
                    assetName = assetName.replace(' ', '')

                    assetCoordinates = lettering.bbox
                    widthThreshold = (assetCoordinates[2] - assetCoordinates[0]) * widthTolerance
                    heightThreshold = (assetCoordinates[3] - assetCoordinates[1]) * heightTolerance

                    # Getting parent component id based on OCG name
                    x_filter = {'operator': 'and',
                                'where': [{'field': 'Name', 'value': assetParent}]}

                    x_filter = json.dumps(x_filter)
                    result, result_code = NX_REST.getTable('Component', xFilter=x_filter)

                    # Check if asset parent exist in NEXUS IC
                    if result['totalRows'] == 0:
                        fileIndexDF['Error'][excel_index] = 1.0
                        fileIndexDF['Error Message'][excel_index] = 'One or more asset parent ' + \
                                                                    'were not found in NEXUS IC. ' + \
                                                                    'See Import Errors file for a detailed list'

                        if isDrawingLegend:
                            errors.append({'Filename': excel_row['Filename'],
                                           'Asset name': assetName,
                                           'Layer name': 'BLOCK TABLE',
                                           'Error': 'Layer OCG (asset parent) was not found in NEXUS IC'})
                        else:
                            errors.append({'Filename': excel_row['Filename'],
                                           'Asset name': assetName,
                                           'Layer name': assetParent,
                                           'Error': 'Layer OCG (asset parent) was not found in NEXUS IC'})

                        print('One or more asset parent were not found in NEXUS IC. See Import Errors file for a detailed list')
                        fileIndexDF.to_excel(outputFile, index=False)
                        continue
                    elif result['totalRows'] > 1:
                        fileIndexDF['Error'][excel_index] = 1.0
                        fileIndexDF['Error Message'][excel_index] = 'One or more asset parent ' + \
                                                                    'has more than one component in NEXUS IC. ' + \
                                                                    'See Import Errors file for a detailed list'
                        if isDrawingLegend:
                            errors.append({'Filename': excel_row['Filename'],
                                           'Asset name': assetName,
                                           'Layer name': 'BLOCK TABLE',
                                           'Error': 'Layer OCG (asset parent) has more than one component in NEXUS IC'})
                        else:
                            errors.append({'Filename': excel_row['Filename'],
                                           'Asset name': assetName,
                                           'Layer name': assetParent,
                                           'Error': 'Layer OCG (asset parent) has more than one component in NEXUS IC'})

                        print('One or more asset parent has more than one component in NEXUS IC. See Import Errors file for a detailed list')
                        fileIndexDF.to_excel(outputFile, index=False)
                        continue

                    assetParentID = result['rows'][0]['Component_ID']

                    # Checking library connection based on drawing name and parent asset component ID
                    x_filter = {'operator': 'and',
                                'where': [{'field': 'Library.Name', 'value': excel_row['Filename'][:-4]},
                                          {'field': 'Component_ID', 'value': assetParentID}]}

                    x_filter = json.dumps(x_filter)
                    result, result_code = NX_REST.getTable('Library_Conn', xFilter=x_filter)

                    if result['totalRows'] == 0:
                        # NEXUS library connection dictionary
                        libConDict = {'Library_ID': libID,
                                     'Component_ID': assetParentID,
                                     'LCT_ID': 3}

                        # Insert library connection in NEXUS
                        result, result_code = NX_REST.createNewRecord('Library_Conn', libConDict, verbose=True)
                        createdConnections += 1
                        fileIndexDF['Created Connections'][excel_index] = createdConnections

                    # Getting parent VN_ID based on component_ID
                    x_filter = {'operator': 'and',
                                'where': [{'field': 'Component_ID', 'value': assetParentID},
                                          {'field': 'Comp_View.Name', 'value': 'Default View'}]}

                    x_filter = json.dumps(x_filter)
                    result, result_code = NX_REST.getTable('View_Node', xFilter=x_filter)

                    # Get CML asset types IDS
                    assetTypes = ['External CML', 'Internal CML',
                                  'Heat Exchanger', 'Package', 'Vessel', 'Tank', 'Piping']
                    assetTypesIDs = NX_REST.getAssetTypesID(assetTypes)

                    # Get CMLs for selected asset parent
                    result, result_code = NX_REST.getAssetChildren(result['rows'][0]['VN_ID'],
                                                                   assetView='Default View',
                                                                   assetTypes=assetTypes)

                    # Count existing CMLs
                    if not (assetParent in parents):
                        parents.append(assetParent)
                        for result_row in result['rows']:
                            if result_row['CT_ID'] == assetTypesIDs[1]:
                                numInternalCMLs += 1
                                fileIndexDF['Number of Internal CMLs'][excel_index] = numInternalCMLs
                            else:
                                numExternalCMLs += 1
                                fileIndexDF['Number of External CMLs'][excel_index] = numExternalCMLs

                    # Get CML component ID and initial coordinates
                    comp_ID = None
                    left_x = None
                    top_y = None
                    right_x = None
                    bottom_y = None

                    for result_row in result['rows']:
                        if lettering.ocg == lettering:
                            tempAssetName = assetParent
                        else:
                            tempAssetName = assetName

                        if result_row['Name'] == tempAssetName:
                            comp_ID = result_row['Component_ID']
                            left_x = assetCoordinates[0]
                            top_y = assetCoordinates[1]
                            right_x = assetCoordinates[2]
                            bottom_y = assetCoordinates[3]
                            layersFound[let_index] = True
                            break
                        else:
                            break_outer_loop = False
                            for sub_let_index, subletter in enumerate(page.letterings):
                                if subletter.ocg in excluded_layers:
                                    continue

                                left_x = min(assetCoordinates[0], subletter.bbox[0])
                                top_y = min(assetCoordinates[1], subletter.bbox[1])
                                right_x = max(assetCoordinates[2], subletter.bbox[2])
                                bottom_y = max(assetCoordinates[3], subletter.bbox[3])
                                currentWidth = right_x - left_x
                                currentHeight = bottom_y - top_y

                                if (lettering.ocg == subletter.ocg) and \
                                        (not layersFound[sub_let_index]) and (currentWidth <= widthThreshold) and \
                                        (currentHeight <= heightThreshold) and \
                                        (result_row['Name'] == assetName + str(subletter)):
                                    comp_ID = result_row['Component_ID']
                                    layersFound[let_index] = True
                                    layersFound[sub_let_index] = True
                                    break_outer_loop = True
                                    break

                            if break_outer_loop:
                                break

                    # Check if CML comp_id was not found
                    if comp_ID == None:
                        ## TODO: To be removed after testing
                        # fileIndexDF['Error'][excel_index] = 1.0
                        # fileIndexDF['Error Message'][excel_index] = 'One or more CML ' + \
                        #                                             'was not found in NEXUS IC. ' + \
                        #                                             'See Import Errors file for a detailed list'
                        # errors.append({'Filename': excel_row['Filename'],
                        #                'Asset name': assetName,
                        #                'Layer name': assetParent,
                        #                'Error': 'CML was not found in NEXUS IC'})
                        # print('One or more CML was not found in NEXUS IC. See Import Errors file for a detailed list')
                        # fileIndexDF.to_excel(outputFile, index=False)
                        continue

                    # TODO: Check logic
                    # Applying rotation and resolution to coordinate
                    # left_x, top_y = applyResAndRot(assetCoordinates[0], assetCoordinates[1],
                    #                                page.height, page.width,
                    #                                rotation=float(page.m_page.rotate),
                    #                                PDF_DPI=pdf_dpi, Screen_DPI=144)
                    #
                    # right_x, bottom_y = applyResAndRot(assetCoordinates[2], assetCoordinates[3],
                    #                                    page.height, page.width,
                    #                                    rotation=float(page.m_page.rotate),
                    #                                    PDF_DPI=pdf_dpi, Screen_DPI=144)

                    # Applying resolution to coordinate
                    left_x = applyRes(left_x, page.width, PDF_DPI=pdf_dpi, Screen_DPI=144)
                    top_y = applyRes(top_y * -1, page.height, PDF_DPI=pdf_dpi, Screen_DPI=144)

                    right_x = applyRes(right_x, page.width, PDF_DPI=pdf_dpi, Screen_DPI=144)
                    bottom_y = applyRes(bottom_y * -1, page.height, PDF_DPI=pdf_dpi, Screen_DPI=144)

                    # Building NEXUS coordinates string
                    nexus_coords = 'M' + str(left_x) + ' ' + str(top_y) + \
                                   'L' + str(right_x) + ' ' + str(top_y) + \
                                   'L' + str(right_x) + ' ' + str(bottom_y) + \
                                   'L' + str(left_x) + ' ' + str(bottom_y)

                    # NEXUS layer dictionary
                    layerDict = {'LT_ID': 3,
                                 'Library_ID': libID,
                                 'LinkLibrary_ID': libID,
                                 'Component_ID': comp_ID,
                                 'Show_Caption': True,
                                 'Colour': 65280,
                                 'Text_Colour': 0,
                                 'Opacity': 25,
                                 'Page': page_index + 1,
                                 'Coordinates': nexus_coords}

                    # Check if layer exist
                    x_filter = {'operator': 'and',
                                'where': [{'field': 'Library_ID', 'value': libID},
                                          {'field': 'Component_ID', 'value': comp_ID},
                                          {'field': 'Coordinates', 'value': nexus_coords}]}

                    x_filter = json.dumps(x_filter)
                    result, result_code = NX_REST.getTable('Layer', xFilter=x_filter)
                    existingLayers += result['totalRows']
                    fileIndexDF['Existing Layers'][excel_index] = existingLayers

                    if result['totalRows'] == 0:
                        # Insert layer in NEXUS
                        result, result_code = NX_REST.createNewRecord('Layer', layerDict, verbose=True)
                        createdLayers += 1
                        fileIndexDF['Created Layers'][excel_index] = createdLayers

                # Export error list
                for let_index, lettering in enumerate(page.letterings):
                    if (not layersFound[let_index]) and (not error_exception[let_index]):
                        fileIndexDF['Error'][excel_index] = 1.0
                        fileIndexDF['Error Message'][excel_index] = 'One or more CML ' + \
                                                                    'was not found in NEXUS IC. ' + \
                                                                    'See Import Errors file for a detailed list'
                        errors.append({'Filename': excel_row['Filename'],
                                       'Asset name': lettering,
                                       'Layer name': lettering.ocg,
                                       'Error': 'CML was not found in NEXUS IC'})
                        fileIndexDF.to_excel(outputFile, index=False)

            # Saving the errors to an excel file
            if len(errors) != 0:
                result_df = pd.DataFrame(errors)
                errorPath = os.path.join(outputfolderPath, 'Import errors.xlsx')
                result_df.to_excel(errorPath, index=False)

        # Updating File index excel file
        fileIndexDF['Working'][excel_index] = ''
        fileIndexDF['Processed'][excel_index] = 1.0
        fileIndexDF.to_excel(outputFile, index=False)

########################################################################################################################
def app_insert_layers(scr_caller, nexus_baseURI, nexus_username, nexus_password, inputFolder,
                      widthTolerance=3.5, heightTolerance=2.5, outputFolder=None):
    if outputFolder == None:
        outputFile = 'FileIndex.xlsx'
    else:
        outputFile = os.path.join(outputFolder, 'FileIndex.xlsx')

    # Reading File Index.xlsx
    if os.path.exists(outputFile):
        outputFileDF = pd.read_excel(outputFile)
    else:
        tempDict = {}
        tempDict['Folder'] = ''
        tempDict['Filename'] = ''
        tempDict['ID'] = ''
        tempDict['Processed'] = ''
        tempDict['Skip'] = ''
        tempDict['Error'] = ''
        tempDict['Error Message'] = ''
        tempFileIndex = [tempDict]
        tempFileIndexDF = pd.DataFrame(tempFileIndex)
        tempFileIndexDF.to_excel(outputFile, index=False)
        outputFileDF = pd.read_excel(outputFile)

    layers = []
    errors = []
    processed_file_index = []
    excluded_layers = ['0', 'C.O.D', 'DEFAULT', 'Inspection Consideration(s)',
                       'Line Dimensions', 'Lines Dimensions', 'line dimensions', 'LINE DIMENSIONS',
                       'Line(s) and ID(s)', 'InspectionConsideration(s)',
                       'Inspection Consideration', 'LineDimensions', 'LINE AND ID']

    drawing_legend_layers = ['BLOCK TABLE', 'BLOCKTABLE']

    # Counting files
    num_files = 0
    filenames = []
    msg = 'Counting files... '
    print(msg)
    SS.pushstatusandprogress(scr_caller, msg, 0, 100)
    for current_dir, subdirs, files in os.walk(inputFolder):
        for i in range(0, len(files)):
            # Skip non-PDF files
            if not files[i].endswith('.pdf'):
                continue
            else:
                tempFileIndexDF = outputFileDF.loc[(outputFileDF['Filename'] == files[i]) &
                                                   (outputFileDF['Folder'] == current_dir)]

                if len(tempFileIndexDF.index) > 0:
                    num_files += 1
                    outputDict = {}
                    outputDict['Folder'] = tempFileIndexDF['Folder'][tempFileIndexDF.index.min()]
                    outputDict['Filename'] = tempFileIndexDF['Filename'][tempFileIndexDF.index.min()]
                    outputDict['ID'] = tempFileIndexDF['ID'][tempFileIndexDF.index.min()]
                    outputDict['Processed'] = tempFileIndexDF['Processed'][tempFileIndexDF.index.min()]
                    outputDict['Skip'] = tempFileIndexDF['Skip'][tempFileIndexDF.index.min()]
                    outputDict['Error'] = tempFileIndexDF['Error'][tempFileIndexDF.index.min()]
                    outputDict['Error Message'] = tempFileIndexDF['Error Message'][tempFileIndexDF.index.min()]
                    filenames.append(outputDict)
                else:
                    num_files += 1
                    outputDict = {}
                    outputDict['Folder'] = current_dir
                    outputDict['Filename'] = files[i]
                    outputDict['ID'] = num_files
                    outputDict['Processed'] = ''
                    outputDict['Skip'] = ''
                    outputDict['Error'] = ''
                    outputDict['Error Message'] = ''
                    filenames.append(outputDict)

    # Loop on drawings
    for file_index, filename in enumerate(filenames):
        msg = 'Processing drawing... ' + str(file_index + 1) + ' of ' + str(len(filenames))
        print('###############################################################')
        print(msg)
        SS.pushstatusandprogress(scr_caller, msg, file_index + 1, num_files)

        if filename['Processed'] == 1 or filename['Skip'] == 1:
            continue

        parents = []
        numExternalCMLs = 0
        numInternalCMLs = 0
        existingLayers = 0
        createdLayers = 0
        existingConnections = 0
        createdConnections = 0

        # Authenticating with NEXUS IC
        NX_REST = NX.NEXUSIC_REST(nexus_baseURI, authentication_type='APIKEY', api_key=nexus_password, max_attempts=2)

        # Getting library id based on drawing name
        x_filter = {'operator': 'and',
                    'where': [{'field': 'Name', 'value': filename['Filename'][:-4]}]}

        x_filter = json.dumps(x_filter)
        result, result_code = NX_REST.getTable('Library', xFilter=x_filter)

        # Check if drawing exist in NEXUS IC
        if result['totalRows'] == 0:
            filenames[file_index]['Error'] = 1.0
            filenames[file_index]['Error Message'] = 'Drawing was not found in NEXUS IC'
            fileIndexDF = pd.DataFrame(filenames)
            fileIndexDF.to_excel(outputFile, index=False)
            continue
        elif result['totalRows'] > 1:
            filenames[file_index]['Error'] = 1.0
            filenames[file_index]['Error Message'] = 'Drawing exist more than one time in NEXUS IC'
            fileIndexDF = pd.DataFrame(filenames)
            fileIndexDF.to_excel(outputFile, index=False)
            continue

        libID = result['rows'][0]['Library_ID']

        # Count library connections
        x_filter = {'operator': 'and',
                    'where': [{'field': 'Library.Name', 'value': filename['Filename'][:-4]}]}

        x_filter = json.dumps(x_filter)
        result, result_code = NX_REST.getTable('Library_Conn', xFilter=x_filter)
        existingConnections = result['totalRows']

        # Reading drawing file
        drawingPath = os.path.join(filename['Folder'], filename['Filename'])
        if os.path.exists(drawingPath):
            doc = mc.mc_Document(open(drawingPath, 'rb'))
        else:
            filenames[file_index]['Error'] = 1.0
            filenames[file_index]['Error Message'] = 'Drawing was not found in folder'
            fileIndexDF = pd.DataFrame(filenames)
            fileIndexDF.to_excel(outputFile, index=False)
            continue

        # Get PDF DPI
        pdf_dpi = 72 / doc.device.unit
        Screen_DPI = 72

        # Loop on pages
        for page_index, page in enumerate(doc.iter_pages()):
            print('Processing page... ' + str(page_index + 1))
            layersFound = [False] * len(page.letterings)
            error_exception = [False] * len(page.letterings)

            # Loop on text
            for let_index, lettering in enumerate(page.letterings):
                print('Processing text... ' + str(let_index + 1) + ' of ' + str(len(page.letterings)))
                isDrawingLegend = False

                # Check if layer OCG is in the exclude list
                if lettering.ocg in excluded_layers:
                    layersFound[let_index] = True
                    continue

                # Check if lettering was found
                if layersFound[let_index]:
                    continue

                # Replacing ocg with lettering name for drawing legend
                if lettering.ocg in drawing_legend_layers:
                    lettering.ocg = lettering
                    isDrawingLegend = True
                    error_exception[let_index] = True

                if lettering.startswith('PSV'): # PSV check
                    assetParent = lettering
                    assetName = lettering
                elif 'PIPING' in filename['Folder']: # Correct piping lettering OCG to match asset parent name in NEXUS
                    assetParent = check_piping_patterns(lettering.ocg)

                    # Lettering pipe support exception
                    if lettering.startswith('P.S.'):
                        assetName = lettering.replace('P.S.', 'PS')
                    else:
                        assetName = check_piping_patterns(lettering)
                else:
                    assetParent = lettering.ocg
                    assetName = lettering

                # Removing spaces from lettering
                assetName = assetName.replace(' ', '')

                assetCoordinates = lettering.bbox
                widthThreshold = (assetCoordinates[2] - assetCoordinates[0]) * widthTolerance
                heightThreshold = (assetCoordinates[3] - assetCoordinates[1]) * heightTolerance

                # Getting parent component id based on OCG name
                x_filter = {'operator': 'and',
                            'where': [{'field': 'Name', 'value': assetParent}]}

                x_filter = json.dumps(x_filter)
                result, result_code = NX_REST.getTable('Component', xFilter=x_filter)

                # Check if asset parent exist in NEXUS IC
                if result['totalRows'] == 0:
                    filenames[file_index]['Error'] = 1.0
                    filenames[file_index]['Error Message'] = 'One or more asset parent were not found in NEXUS IC'
                    fileIndexDF = pd.DataFrame(filenames)
                    fileIndexDF.to_excel(outputFile, index=False)
                    continue
                elif result['totalRows'] > 1:
                    filenames[file_index]['Error'] = 1.0
                    filenames[file_index]['Error Message'] = 'One or more asset parent has more than one component in NEXUS IC'
                    fileIndexDF = pd.DataFrame(filenames)
                    fileIndexDF.to_excel(outputFile, index=False)
                    continue

                assetParentID = result['rows'][0]['Component_ID']

                # Checking library connection based on drawing name and parent asset component ID
                x_filter = {'operator': 'and',
                            'where': [{'field': 'Library.Name', 'value': filename['Filename'][:-4]},
                                      {'field': 'Component_ID', 'value': assetParentID}]}

                x_filter = json.dumps(x_filter)
                result, result_code = NX_REST.getTable('Library_Conn', xFilter=x_filter)

                if result['totalRows'] == 0:
                    # NEXUS library connection dictionary
                    libConDict = {'Library_ID': libID,
                                 'Component_ID': assetParentID,
                                 'LCT_ID': 3}

                    # Insert library connection in NEXUS
                    result, result_code = NX_REST.createNewRecord('Library_Conn', libConDict, verbose=True)
                    createdConnections += 1

                # Getting parent VN_ID based on component_ID
                x_filter = {'operator': 'and',
                            'where': [{'field': 'Component_ID', 'value': assetParentID},
                                      {'field': 'Comp_View.Name', 'value': 'Default View'}]}

                x_filter = json.dumps(x_filter)
                result, result_code = NX_REST.getTable('View_Node', xFilter=x_filter)

                # Get CML asset types IDS
                assetTypes = ['External CML', 'Internal CML',
                              'Heat Exchanger', 'Package', 'Vessel', 'Tank', 'Piping', 'PRD']
                assetTypesIDs = NX_REST.getAssetTypesID(assetTypes)

                # Get CMLs for selected asset parent
                result, result_code = NX_REST.getAssetChildren(result['rows'][0]['VN_ID'],
                                                               assetView='Default View',
                                                               assetTypes=assetTypes)

                # Get CML component ID and initial coordinates
                comp_ID = None
                left_x = None
                top_y = None
                right_x = None
                bottom_y = None

                for result_row in result['rows']:
                    if lettering.ocg == lettering:
                        tempAssetName = assetParent
                    else:
                        tempAssetName = assetName

                    if result_row['Name'] == tempAssetName:
                        comp_ID = result_row['Component_ID']
                        left_x = assetCoordinates[0]
                        top_y = assetCoordinates[1]
                        right_x = assetCoordinates[2]
                        bottom_y = assetCoordinates[3]
                        layersFound[let_index] = True
                        break
                    else:
                        break_outer_loop = False
                        for sub_let_index, subletter in enumerate(page.letterings):
                            if subletter.ocg in excluded_layers:
                                continue

                            left_x = min(assetCoordinates[0], subletter.bbox[0])
                            top_y = min(assetCoordinates[1], subletter.bbox[1])
                            right_x = max(assetCoordinates[2], subletter.bbox[2])
                            bottom_y = max(assetCoordinates[3], subletter.bbox[3])
                            currentWidth = right_x - left_x
                            currentHeight = bottom_y - top_y

                            if (lettering.ocg == subletter.ocg) and \
                                    (not layersFound[sub_let_index]) and (currentWidth <= widthThreshold) and \
                                    (currentHeight <= heightThreshold) and \
                                    (result_row['Name'] == assetName + str(subletter)):
                                comp_ID = result_row['Component_ID']
                                layersFound[let_index] = True
                                layersFound[sub_let_index] = True
                                break_outer_loop = True
                                break

                        if break_outer_loop:
                            break

                # Check if CML comp_id was not found
                if comp_ID == None:
                    continue

                # Applying resolution to coordinate
                left_x = applyRes(left_x, page.width, PDF_DPI=pdf_dpi, Screen_DPI=144)
                top_y = applyRes(top_y * -1, page.height, PDF_DPI=pdf_dpi, Screen_DPI=144)

                right_x = applyRes(right_x, page.width, PDF_DPI=pdf_dpi, Screen_DPI=144)
                bottom_y = applyRes(bottom_y * -1, page.height, PDF_DPI=pdf_dpi, Screen_DPI=144)

                # Building NEXUS coordinates string
                nexus_coords = 'M' + str(left_x) + ' ' + str(top_y) + \
                               'L' + str(right_x) + ' ' + str(top_y) + \
                               'L' + str(right_x) + ' ' + str(bottom_y) + \
                               'L' + str(left_x) + ' ' + str(bottom_y)

                # NEXUS layer dictionary
                layerDict = {'LT_ID': 3,
                             'Library_ID': libID,
                             'LinkLibrary_ID': libID,
                             'Component_ID': comp_ID,
                             'Show_Caption': True,
                             'Colour': 65280,
                             'Text_Colour': 0,
                             'Opacity': 25,
                             'Page': page_index + 1,
                             'Coordinates': nexus_coords}

                # Check if layer exist
                x_filter = {'operator': 'and',
                            'where': [{'field': 'Library_ID', 'value': libID},
                                      {'field': 'Component_ID', 'value': comp_ID},
                                      {'field': 'Coordinates', 'value': nexus_coords}]}

                x_filter = json.dumps(x_filter)
                result, result_code = NX_REST.getTable('Layer', xFilter=x_filter)
                existingLayers += result['totalRows']

                if result['totalRows'] == 0:
                    # Insert layer in NEXUS
                    result, result_code = NX_REST.createNewRecord('Layer', layerDict, verbose=True)
                    createdLayers += 1

            # Export error list
            for let_index, lettering in enumerate(page.letterings):
                if (not layersFound[let_index]) and (not error_exception[let_index]):
                    filenames[file_index]['Error'] = 1.0
                    filenames[file_index]['Error Message'] = 'One or more CML was not found in NEXUS IC'
                    fileIndexDF = pd.DataFrame(filenames)
                    fileIndexDF.to_excel(outputFile, index=False)

        # Updating File index excel file
        filenames[file_index]['Processed'] = 1.0
        fileIndexDF = pd.DataFrame(filenames)
        fileIndexDF.to_excel(outputFile, index=False)

########################################################################################################################
def app_insert_library(scr_caller, nexus_baseURI, nexus_username, nexus_password, inputFolder, outputFolder=None):
    if outputFolder == None:
        outputFile = 'FileIndex.xlsx'
    else:
        outputFile = os.path.join(outputFolder, 'FileIndex.xlsx')

    # Counting files
    num_files = 0
    filenames = []
    msg = 'Counting files... '
    print(msg)
    SS.pushstatusandprogress(scr_caller, msg, 0, 100)
    for current_dir, subdirs, files in os.walk(inputFolder):
        for i in range(0, len(files)):
            # Skip non-PDF files
            if not files[i].endswith('.pdf'):
                continue
            else:
                num_files += 1
                outputDict = {}
                outputDict['Folder'] = current_dir
                outputDict['Filename'] = files[i]
                outputDict['ID'] = num_files
                outputDict['Error'] = ''
                outputDict['Error Message'] = ''
                filenames.append(outputDict)

    # Loop on drawings
    for file_index, filename in enumerate(filenames):
        msg = 'Importing drawing... ' + str(file_index + 1) + ' of ' + str(len(filenames))
        print('###############################################################')
        print(msg)
        SS.pushstatusandprogress(scr_caller, msg, file_index + 1, num_files)

        # Authenticating with NEXUS IC
        NX_REST = NX.NEXUSIC_REST(nexus_baseURI, authentication_type='APIKEY', api_key=nexus_password, max_attempts=2)

        file_path = os.path.join(filename['Folder'], filename['Filename'])
        binary_data = open(file_path, 'rb')
        binary_data = binary_data.read()
        result, result_code = NX_REST.importLibrary('Inspection Drawings', filename['Filename'][:-4],
                                                    file_path, binary_data, verbose=True)

        if result_code != 200:
            filenames[file_index]['Error'] = 1.0
            filenames[file_index]['Error Message'] = str(result)
            fileIndexDF = pd.DataFrame(filenames)
            fileIndexDF.to_excel(outputFile, index=False)

########################################################################################################################

if __name__ == "__main__":
    ############################################################################################
    # User Inputs
    ############################################################################################

    ############################################################################################
    # Script logic starts here
    ############################################################################################
    scr_StartTime = datetime.datetime.now()

    ############################################################################################
    scr_EndTime = datetime.datetime.now()
    elapsedTime = scr_EndTime - scr_StartTime
    print('Data processing completed.....runtime: %s' % (str(elapsedTime)))
