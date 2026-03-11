import logging


def pushstatusandprogress(scr_caller, status, progress, total):
    # Push current status and progress to form
    # No return
    pushstatus(scr_caller, status)
    pushprogress(scr_caller, progress, total)


def pushstatus(scr_caller, status):
    # Push current status to form
    # No return
    scr_caller.status_signal.emit(status)


def pushprogress(scr_caller, progress, total):
    progress = int((progress / total) * 100)

    if progress > 100:
        progress = 100

    scr_caller.progress_signal.emit(progress)


def set_version():
    pyinstaller_versionfile.create_versionfile(
        output_file=_version.__output_file__,
        version=_version.__version__,
        company_name=_version.__company_name__,
        file_description=_version.__description__,
        internal_name=_version.__internal_name__,
        legal_copyright=_version.__legal_copyright__,
        original_filename=_version.__original_filename__,
        product_name=_version.__legal_copyright__)
    return None


def set_logger(name, log_file, formatter=None, log_lvl=logging.INFO, iostream=False):
    """
    Setup logger with standard format.

    :param name: (``string``) - logger name
    :param log_file: (``string``) - file name
    :param formatter: (``string``) - format string
    :param log_lvl: (``int``|``logger level obj``) - integer of logger level or
    :param iostream (``bool``) - if ``True`` or ``None``
    :return: (``object``) - logger
    """
    # ln, fn, dn = 7, 15, 3,
    # logger_formats = {1: '%(asctime)s - [%(levelname)7s] - [%(filename)15s:%(lineno)3d] - %(message)s',
    #                   2: '%(asctime)s - [%(levelname)s] - [%(filename)15s:%(lineno)d] - %(message)s',
    #                   3: f'%(asctime)s - [%(levelname){ln}s] - [%(filename){fn}s:%(lineno){dn}d] - %(message)s'}

    if formatter is None:
        formatter = '%(asctime)s - [%(levelname)7s] - [%(filename)15s:%(lineno)3d] - %(message)s'
    file_handler = logging.FileHandler(log_file, mode='w')
    file_handler.setFormatter(logging.Formatter(formatter))
    file_handler.encoding = 'utf-8'
    handlers = [file_handler]
    if iostream:
        stdout_handler = logging.StreamHandler(stream=sys.stdout)
        handlers.append(stdout_handler)
    logging.basicConfig(level=log_lvl, format=formatter, handlers=handlers)
    logger = logging.getLogger(name)
    return logger


def start_logger(logger_name='logger', log_lvl=logging.DEBUG, log_file='log.txt', iostream=False):
    """This function starts a logger with a standard format.

    :param logger_name (``string``) - logger name
    :param log_lvl: (``int``|``logger level obj``) - integer of logger level or
    :param log_file: (``string``) - full path of log file, recommended Path(__file__).stem + '_log.txt'
    :param iostream (``bool``) - if ``True`` activates isstream handler
    :return: (``logger object``) - logger
    """
    logger = set_logger(logger_name, log_lvl=log_lvl, log_file=log_file, iostream=iostream)
    logger.info('log_lvl: ' + logging.getLevelName(log_lvl))
    return logger


def load_lc():
    return 'e9yuJ0M7axWVN6lTbandNTlHV4H8lfwuZaSfIy6JIzkMRepdcn3kRHygaaWBJ61od9GilCv3b4i5IUsZIfkJxgpWYC2OVRumcQ2gVQJgRhCrIu60M8TVcIxuNhDjUA4PMmzgEX4MMIyYwHi0TwG1lfjYZzWz5Bz9ZMUXRjlJckGAxNv6euWC1wlCbun2RSWwZoXHJmzqapWj9GueIYjMoWi3NySU45wbIziUwziWT2mzFjt2ZKU6Z9pBcMn9NM08Ilj1oJi8Srm99ik5ehSaIwsnIxkP5IhZbrWKVCMWYpXuNJ0zIcjtoIiCQJ2CFqyPdWG4VpyUIRiww4ieQZ2j9rtJcDGvFKu8eaSnIg6vIoiKIZsrI3kBNF1GcF3KRdvEbHWrVny5SeUZQqi0O5idIAxoMBzFMg0rIxiewdirRJGYFH0FZyUUllz5ci3jVzlMZjCnIW6kIjjOIbwVMmjuQAtSMUDAU5tmMxDLESibLICnJrEaYfX9R7lbREX7hbwiaJXIJDlic9ygI56mIXjxIewgMhjvUZtMMxDUIstYMfTNYeifLOCVJhF0bqWTFXp7b4ELFzkhZLHMJGl5cV3XMAi9O6i4J8q8bS2GRy57LVmKN9hfc6naRnlHcQkBBpvfd0XDRWs4b22U9ArpLsmNNZvkbVSBItsfICkFlwQCQsWDRmkrcpmwV5zSc6y0I467IyjFUrwnLXjrIcy0OcC44NxxNtya4KxUOFDQY4iYfLQ1=6=252e3d0914a4d5f85ed8169771f8b56b78c8c7f7f21ab25850dd345b7ed166602bd7f5da587f4ea4c059c51886e4fdb79fc6e32511358e9fa845503a74e5303d6dfdb7bf5c3aaa5ea749637b1e82b0612f45834650870da015eb92c6b01e58dcb7ce6e2d2199984a636a4f82732c89687d59df9ab4ecbb06e28a68601ca2164944a5c8ed8b11a7622240f0947d66d9ac54f765eabfb162005108422d42a20199e4243a8ed22ff151e8be58e2a984b76d66654585d3fc4a47a2236b4eea599078ccea6e240932dd090b7c64bc341464bdd1b3bec608670fd85a000501f88c65dc76adee8cc7c4b4e18e13890dea7a1784975a67027f25cab54ca204a6ea081eae796015d475ecb4844957e00ca23b4038a9392e07fbbadc422e7edf6191aa9882493ef67d6b0ba331430ac8721eb9d9afc16f2a021223d57b2be4bb4416c011bface11a7b2d5bc0eb7554b5f6d76e93c01f5f68926a8b9ce5785d3c8289838d602fcd94d1c480f3ce05891849847101160315ab269aacb73a11711769b572cc626804f284e0dd8e11d20b6e1e0fd5b2d4778e86440f8febbdc39572d6994865f6a82aa7a10cfe776af7ba42b00abdb53cd204f2e5fe9add1d2cd1a92c114df0e3e94231c6b89b6fc4ff85e3a11bfb4f4659da951263177a9b1adcda88800227e836cf255ce7804d42ac890c20e4a71291253dc97d918c9aea8d3632a7c97a0d65b'


if __name__ == "__main__":
    # User input
    function_test = ''

    pushprogress(None, 1000, 2500)
