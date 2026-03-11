import sys
import os
import json
import datetime
import pandas as pd
import SupportScript as SS
from pynexusic import NEXUSIC_RESTAPI as NX


########################################################################################################################
def sort_dataframe(df, soft_col):
    asc = [True] * len(soft_col)
    df2 = df.sort_values(by=soft_col, ascending=asc).reset_index()
    df2.drop(['index'], axis=1, inplace=True)
    return df2


########################################################################################################################
def count_files(fileIndexDF):
    num_files = 0
    for excel_index, excel_row in fileIndexDF.iterrows():
        num_files += 1
    return num_files


########################################################################################################################
def get_duplicate_library(nexus_baseURI, nexus_username, nexus_password, lib_type, outputfile,
                          lib_name=None, scr_caller=None):
    # Authenticating with NEXUS IC
    NX_REST = NX.NEXUSIC_REST(nexus_baseURI, authentication_type='APIKEY', api_key=nexus_password, max_attempts=2,
                              verbose=True)

    # Getting library id based on name filter and type
    x_filter = {'operator': 'and',
                'where': [{'field': 'Library_Type.Name', 'value': lib_type}]}

    if lib_name != None:
        if '%' in lib_name:
            x_filter['where'].append({'field': 'Name', 'method': 'like', 'value': str(lib_name)})
        else:
            x_filter['where'].append({'field': 'Name', 'value': str(lib_name)})

    x_filter = json.dumps(x_filter)
    result, result_code = NX_REST.getTable('Library', xFilter=x_filter)

    nx_output = []
    for row_i, row in enumerate(result['rows']):
        msg = 'Row ' + str(row_i + 1) + ' of ' + str(len(result['rows']))
        print(msg)
        if scr_caller != None:
            SS.pushstatusandprogress(scr_caller, msg, row_i + 1, len(result['rows']))

        record = {'Library ID': row['Library_ID'],
                  'Name': row['Name']}

        if 'Description' in row.keys():
            record['Description'] = row['Description']
        else:
            record['Description'] = ''

        record['Duplicate'] = ''
        record['Exec'] = '=IF(C' + str(row_i + 2) + '="","","Yes")'

        if 'Connected_To' in row.keys():
            record['Connected To'] = row['Connected_To']
        else:
            record['Connected To'] = ''

        nx_output.append(record)

    msg = 'Creating data frame and sort...'
    print(msg)
    if scr_caller != None:
        SS.pushstatusandprogress(scr_caller, msg, 0, 100)

    df = pd.DataFrame(nx_output)
    df = sort_dataframe(df, ['Name', 'Library ID'])

    # Adding duplicate formula
    for row_i, row in df.iterrows():
        msg = 'Adding formulas ' + str(row_i + 1) + ' of ' + str(len(result['rows']))
        print(msg)
        if scr_caller != None:
            SS.pushstatusandprogress(scr_caller, msg, row_i + 1, len(result['rows']))

        df['Duplicate'][row_i] = '=IF(B' + str(row_i + 2) + '=B' + str(row_i + 3) + ',"Duplicate","Good")'
        df['Exec'][row_i] = '=IF(C' + str(row_i + 2) + '="","","Yes")'

    msg = 'Saving data to excel...'
    print(msg)
    if scr_caller != None:
        SS.pushstatusandprogress(scr_caller, msg, 0, 100)
    df.to_excel(outputfile, index=False)


########################################################################################################################
def update_library(nexus_baseURI, nexus_username, nexus_password, input_xlsx, scr_caller=None):
    # Reading File Index.xlsx
    df = pd.read_excel(input_xlsx)

    # Count files to be processed
    num_files = count_files(df)

    # Authenticating with NEXUS IC
    NX_REST = NX.NEXUSIC_REST(nexus_baseURI, authentication_type='APIKEY', api_key=nexus_password, max_attempts=2,
                              verbose=True)
    NX_REST.verbose = False

    # Loop on rows
    for excel_index, excel_row in df.iterrows():
        msg = 'Updating row... ' + str(excel_index + 1) + ' of ' + str(num_files)
        print('########################################################################')
        print(msg)
        if scr_caller != None:
            SS.pushstatusandprogress(scr_caller, msg, excel_index + 1, num_files)

        if excel_row['Exec'] == 'Yes':
            update_body = {'Description': excel_row['Description']}
            print('Updating row...')
            result, result_code = NX_REST.execUpdate('Library',
                                                     str(excel_row['Library ID']),
                                                     update_body)


########################################################################################################################

if __name__ == "__main__":
    ############################################################################################
    # User Inputs
    ############################################################################################
    nexus_baseURI = ''
    nexus_username = ''
    nexus_password = ''
    excel_file = 'NEXUS Library Items.xlsx'
    lib_name = None
    lib_type = 'Inspection Drawings'

    ############################################################################################
    # Script logic starts here
    ############################################################################################
    scr_StartTime = datetime.datetime.now()

    get_duplicate_library(nexus_baseURI, nexus_username, nexus_password,
                          lib_type, excel_file, lib_name=lib_name)

    # update_library(nexus_baseURI, nexus_username, nexus_password, excel_file)

    ############################################################################################
    scr_EndTime = datetime.datetime.now()
    elapsedTime = scr_EndTime - scr_StartTime
    print('Data processing completed.....runtime: %s' % (str(elapsedTime)))
