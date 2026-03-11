__version__ = '1.3.7'
__company_name__ = 'Wood PLC'
__description__ = 'NEXUS_Layers_Importer'
__author__ = 'Jody Carter'
__email__ = 'Jody.Carter@woodplc.com'
__internal_name__ = "OXY_PDF_Print"
__legal_copyright__ = "Copyright © 2020, 2022, 2025 Wood PLC"
__original_filename__ = "py_utility.py"
__product_name__ = "NEXUS_Layers_Importer"
__output_file__ = "app_version_info.py"

if __name__ == '__main__':
    import pyinstaller_versionfile


    def set_version():
        pyinstaller_versionfile.create_versionfile(
            output_file=__output_file__,
            version=__version__,
            company_name=__company_name__,
            file_description=__description__,
            internal_name=__internal_name__,
            legal_copyright=__legal_copyright__,
            original_filename=__original_filename__,
            product_name=__legal_copyright__)
        return None


    set_version()
