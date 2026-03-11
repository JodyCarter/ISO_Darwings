import minecart
from minecart.content import Lettering
import pdfminer
from pdfminer import utils
from pdfminer.pdfdocument import PDFDocument
from pdfminer.pdfinterp import PDFContentParser, PDFInterpreterError
from pdfminer.psparser import PSEOF, PSKeyword, PSLiteral, keyword_name, settings, ESC_STRING
from pdfminer.pdftypes import PDFObjRef, PDFStream
from pdfminer.pdfpage import PDFPage
import numbers
import logging
import six  # Python 2+3 compatibility

log = logging.getLogger(__name__)

SCRIPT_VERSION = '1.1.0'

# Override!
# Adding forward slash (/) to the ESC_STRING dictionary to be able to read this character from PDF files
# This is a bug in pdfminer library
ESC_STRING[b'/'] = 47

##################### Minecart Classes ######################
class mc_ColoredInterpreter(minecart.miner.ColoredInterpreter):
    def __init__(self, *args, **kwargs):
        super(mc_ColoredInterpreter, self).__init__(*args, **kwargs)

        # Override!
        self.ocg = None

    # Override!
    # These functions are overridden to get the OC property from a stream
    # stroke
    def do_S(self):
        # Override!
        # Passing ocg name to paint_path function
        self.device.paint_path(self.graphicstate, True, False, False, self.curpath, self.ocg)
        self.curpath = []
        return

    # fill
    def do_f(self):
        # Override!
        # Passing ocg name to paint_path function
        self.device.paint_path(self.graphicstate, False, True, False, self.curpath, self.ocg)
        self.curpath = []
        return

    # fill-even-odd
    def do_f_a(self):
        # Override!
        # Passing ocg name to paint_path function
        self.device.paint_path(self.graphicstate, False, True, True, self.curpath, self.ocg)
        self.curpath = []
        return

    # fill-and-stroke
    def do_B(self):
        # Override!
        # Passing ocg name to paint_path function
        self.device.paint_path(self.graphicstate, True, True, False, self.curpath, self.ocg)
        self.curpath = []
        return

    # fill-and-stroke-even-odd
    def do_B_a(self):
        # Override!
        # Passing ocg name to paint_path function
        self.device.paint_path(self.graphicstate, True, True, True, self.curpath, self.ocg)
        self.curpath = []
        return

    # Show text, allowing individual glyph positioning
    def do_TJ(self, seq):
        """Show text, allowing individual glyph positioning"""
        if self.textstate.font is None:
            if settings.STRICT:
                raise PDFInterpreterError('No font specified!')
            return
        self.device.render_string(self.textstate, seq, self.ncs,
                                  self.graphicstate.copy(), ocgName=self.ocg)
        return

    def execute(self, streams):
        try:
            parser = PDFContentParser(streams)
        except PSEOF:
            # empty page
            return
        while 1:
            try:
                (_, obj) = parser.nextobject()
            except PSEOF:
                break
            if isinstance(obj, PSKeyword):
                name = keyword_name(obj)
                method = 'do_%s' % name.replace('*', '_a').replace('"', '_w').replace("'", '_q')
                if hasattr(self, method):
                    func = getattr(self, method)
                    nargs = six.get_function_code(func).co_argcount - 1
                    if nargs:
                        args = self.pop(nargs)
                        log.debug('exec: %s %r', name, args)
                        if len(args) == nargs:
                            func(*args)
                    else:
                        log.debug('exec: %s', name)
                        func()
                else:
                    if settings.STRICT:
                        raise PDFInterpreterError('Unknown operator: %r' % name)
            # Override!
            # Storing the ocg name
            elif isinstance(obj, PSLiteral):
                if obj.name[0:2] == 'oc' and len(obj.name) > 2:
                    obj_id = self.resources['Properties'][obj.name].objid
                    document = self.resources['Properties'][obj.name].doc
                    self.ocg = PDFObjRef(document, obj_id, None).resolve()['Name'].decode("utf-8")

                self.push(obj)
            else:
                self.push(obj)
        return

class mc_Shape(minecart.content.Shape):
    def __init__(self, stroke, fill, evenodd, path, ocg=None):
        super(mc_Shape, self).__init__(stroke, fill, evenodd, path)
        # Override!
        # The follow attribute was added as a modification to the minecart shape class
        self.ocg = ocg

class mc_Lettering(minecart.content.Lettering):
    def __new__(cls, data, font, bbox, horizontal=True, ocg=None):
        loc_str = six.text_type.__new__(cls, data)
        x1, y1, x2, y2 = bbox  #pylint: disable=C0103
        loc_str.bbox = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
        loc_str.horizontal = horizontal
        loc_str.font = font
        # Override!
        # The follow attribute was added as a modification to the minecart shape class
        loc_str.ocg = ocg
        return loc_str

    def __init__(self, data, font, bbox, horizontal, ocg=None):
        super(Lettering, self).__init__()

    # Override!
    def get_ocg(self):
        return self.ocg

class mc_DevicLoader(minecart.miner.DeviceLoader):
    # Override!
    # Added the ocgName parameter
    def paint_path(self, graphicstate, stroked, filled, evenodd, path, ocgName=None):
        # Converts path to device coordinates and adds the path to the page
        device_path = []
        for segment in path:
            coords = iter(segment[1:])
            new_seg = [segment[0]]
            for x in coords:  #pylint: disable=C0103
                y = next(coords)  #pylint: disable=C0103
                new_seg.extend(pdfminer.utils.apply_matrix_pt(self.ctm, (x, y)))

            device_path.append(tuple(new_seg))

        stroke = minecart.miner.StrokeState.from_gs(graphicstate) if stroked else None
        fill = minecart.miner.FillState.from_gs(graphicstate) if filled else None

        # Override!
        # mc_shape is used to pass the OCG
        self.page.add_shape(mc_Shape(stroke, fill, evenodd, device_path, ocg=ocgName))

    # Override!
    # Added missing arguments in minecart (ncs, graphicstate)
    def render_char(self, matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate):
        # Essentials copied from
        # pdfminer.converter.PDFLayoutAnalyzer.render_char
        text = font.to_unichr(cid)
        textwidth = font.char_width(cid)
        textdisp = font.char_disp(cid)
        item = pdfminer.layout.LTChar(matrix, font, fontsize, scaling, rise,
                                      text, textwidth, textdisp, ncs, graphicstate)
        self.str_container.add(item)
        return item.adv

    # Override!
    def render_string(self, textstate, seq, ncs, graphicstate, ocgName=None):
        matrix = utils.mult_matrix(textstate.matrix, self.ctm)
        font = textstate.font
        fontsize = textstate.fontsize
        scaling = textstate.scaling * .01
        charspace = textstate.charspace * scaling
        wordspace = textstate.wordspace * scaling
        rise = textstate.rise
        if font.is_multibyte():
            wordspace = 0
        dxscale = .001 * fontsize * scaling
        if font.is_vertical():
            textstate.linematrix = self.render_string_vertical(
                seq, matrix, textstate.linematrix, font, fontsize,
                scaling, charspace, wordspace, rise, dxscale, ncs,
                graphicstate, ocgName)
        else:
            textstate.linematrix = self.render_string_horizontal(
                seq, matrix, textstate.linematrix, font, fontsize,
                scaling, charspace, wordspace, rise, dxscale, ncs,
                graphicstate, ocgName)
        return

    # Override!
    def render_string_horizontal(self, *args):
        return self.render_string_hv('horizontal', *args)

    # Override!
    def render_string_vertical(self, *args):
        return self.render_string_hv('vertical', *args)

    # Override!
    # Added missing arguments in minecart (ncs, graphicstate)
    # Added ocgName in the arguments
    def render_string_hv(self, hv, seq, matrix, vec, font, fontsize,
                         scaling, charspace, wordspace, rise,
                         dxscale, ncs, graphicstate, ocgName=None):
        """
        Calculate the bounding box in user coordinates for a string.

        `hv` -- one of 'horizontal' or 'vertical', for the type of string to
                render
        `seq` -- The array of strings/numbers to render
        `matrix` -- The matrix mapping text coordinates to user coordinates,
                    (T_m x CTM, part of T_rm)
        `vec` -- the user coordinates of the text origin
        `font` -- the font to use for rendering the string
        `fontsize` -- the fontsize in the text state
        `scaling` -- the horizontal scaling factor (Tz * .01)
        `charspace` -- additional space to insert b/ween characters, scaled
                       (Tc * Tz * .01) in text coordinates
        `wordspace` -- additional space to insert b/ween words, scaled
                       (Tw * Tz * .01) in text coordinates
        `rise` -- the text rise parameter, scaled (Ts * Tz * .01) in text
                  coordinates
        `dxscale` -- the size in user coordinates to skip when rendering `1`.

        """
        vec = list(vec)
        hv = ('horizontal', 'vertical').index(hv)
        needcharspace = False
        for obj in seq:
            if isinstance(obj, numbers.Number):
                vec[hv] -= obj * dxscale
                needcharspace = True
            else:
                string = []
                self.str_container = pdfminer.layout.LTExpandableContainer()
                for cid in font.decode(obj):
                    if needcharspace:
                        vec[hv] += charspace
                    vec[hv] += self.render_char(
                        pdfminer.utils.translate_matrix(matrix, vec),
                        font, fontsize, scaling, rise, cid, ncs, graphicstate)
                    if cid == 32 and wordspace:
                        vec[hv] += wordspace
                    needcharspace = True
                    string.append(font.to_unichr(cid))
                self.page.add_lettering(mc_Lettering(
                    u''.join(string), font, self.str_container.bbox, hv == 0, ocg=ocgName))
                self.str_container = None
        return tuple(vec)

class mc_Document(minecart.miner.Document):
    # Override!
    def __init__(self, pdffile):
        res_mgr = pdfminer.pdfinterp.PDFResourceManager()
        self.device = mc_DevicLoader(res_mgr)
        self.interpreter = mc_ColoredInterpreter(res_mgr, self.device)
        self.parser = pdfminer.pdfparser.PDFParser(pdffile)
        self.doc = pdfminer.pdfdocument.PDFDocument(self.parser)
        self.parser.set_document(self.doc)

    # Override!
    def iter_pages(self):
        "Iterate through all the pages in a document."
        for page in PDFPage.create_pages(self.doc):
            self.interpreter.process_page(page)
            yield self.device.page

    # Override!
    def get_page(self, num):
        """
        Get a specific page in the document.

        The number refers to the 0-based index of the page in the document
        display order, not the numbering system used in the document.

        """
        for i, page in enumerate(PDFPage.create_pages(self.doc)):
            if i == num:
                self.interpreter.process_page(page)
                return self.device.page

######################################################################################
##################################### Run Script #####################################
if __name__ == "__main__":
    pdffile = r'C:\Users\mahmoud.aboelatta\Desktop\Atlantic Drawings\Test\PIPING\T2-14-260-1(I).pdf'
    pdffile = open(pdffile, 'rb')

    # Initiating the modified minecart document classe
    doc = mc_Document(pdffile)

    # Get page 1
    page = doc.get_page(0)

    # Print layer names
    for shape in page.shapes:
        print(shape.ocg)

    # Iterate through all cached objects in the document
    streams = []

    for i in doc.doc._cached_objs:
        if isinstance(doc.doc._cached_objs[i][0], PDFStream):
            stream_id = doc.doc._cached_objs[i][0].objid
            obj_stream = PDFObjRef(doc.doc, stream_id, None)
            resolved_obj = obj_stream.resolve()
            streams.append(resolved_obj)
            streams_parser = PDFContentParser(streams)

    for stream in streams:
        print(stream.data)