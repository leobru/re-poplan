#include "poplan/console.hpp"

#include "poplan/machine.hpp"

#include <array>
#include <cstdint>
#include <cstdlib>
#include <iomanip>
#include <istream>
#include <iostream>
#include <ostream>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

namespace poplan {

namespace {

constexpr std::uint16_t input_control = 020364;
constexpr std::uint16_t output_control = 020367;
constexpr std::uint16_t input_buffer = 020400;
constexpr std::uint16_t output_buffer = 020440;
constexpr std::size_t input_capacity = (020411 - input_buffer + 1) * 6;
constexpr std::size_t output_capacity = (020455 - output_buffer + 1) * 6;
constexpr std::uint8_t gost_eof = 0377;
constexpr std::uint8_t gost_newline = 0214;
constexpr std::uint8_t gost_overline = 0115;

std::uint8_t ascii_to_gost(unsigned char byte)
{
    if (byte >= '0' && byte <= '9') {
        return static_cast<std::uint8_t>(byte - '0');
    }

    static constexpr char latin[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
    static constexpr std::uint8_t latin_gost[] = {
        0040, 0042, 0061, 0077, 0045, 0100, 0101, 0055, 0102,
        0103, 0052, 0104, 0054, 0105, 0056, 0060, 0106, 0107,
        0110, 0062, 0111, 0112, 0113, 0065, 0063, 0114,
    };
    if (byte >= 'a' && byte <= 'z') {
        byte = static_cast<unsigned char>(byte - 'a' + 'A');
    }
    for (std::size_t index = 0; latin[index] != '\0'; ++index) {
        if (byte == static_cast<unsigned char>(latin[index])) {
            return latin_gost[index];
        }
    }

    switch (byte) {
    case ' ': return 0017;
    case '+': return 0012;
    case '-': return 0013;
    case '/': return 0014;
    case ',': return 0015;
    case '.': return 0016;
    case '@': return 0021;
    case '(': return 0022;
    case ')': return 0023;
    case '=': return 0025;
    case ';': return 0026;
    case '[': return 0027;
    case ']': return 0030;
    case '*': return 0031;
    case '`': return 0032;
    case '\'': return 0033;
    case '#': return 0034;
    case '<': return 0035;
    case '>': return 0036;
    case ':': return 0037;
    case '^': return gost_overline;
    case '&': return 0121;
    case '~': return 0123;
    case '%': return 0126;
    case '$': return 0127;
    case '|': return 0130;
    case '_': return 0132;
    case '!': return 0133;
    case '"': return 0134;
    case '?': return 0136;
    default: return 0017;
    }
}

std::uint8_t unicode_to_gost(std::uint32_t codepoint)
{
    if (codepoint <= 0x7f) {
        return ascii_to_gost(static_cast<unsigned char>(codepoint));
    }

    // GOST-10859 follows Russian alphabetical order through Щ, then places
    // Ъ at 0135 and resumes Ы..Я at 0072..0076. Lowercase Unicode input uses
    // the same uppercase-only terminal codes.
    if (codepoint >= 0x0410 && codepoint <= 0x0429) {
        return static_cast<std::uint8_t>(0040 + codepoint - 0x0410);
    }
    if (codepoint >= 0x0430 && codepoint <= 0x0449) {
        return static_cast<std::uint8_t>(0040 + codepoint - 0x0430);
    }
    if (codepoint == 0x042a || codepoint == 0x044a) {
        return 0135;
    }
    if (codepoint >= 0x042b && codepoint <= 0x042f) {
        return static_cast<std::uint8_t>(0072 + codepoint - 0x042b);
    }
    if (codepoint >= 0x044b && codepoint <= 0x044f) {
        return static_cast<std::uint8_t>(0072 + codepoint - 0x044b);
    }

    switch (codepoint) {
    case 0x2018: return 0032;
    case 0x2019: return 0033;
    case 0x2015: return 0131;
    case 0x2032: return 0137;
    case 0x203e: return 0115;
    case 0x2191: return 0021;
    case 0x2227: return 0121;
    case 0x2228: return 0120;
    case 0x2260: return 0034;
    case 0x2261: return 0125;
    case 0x2264: return 0116;
    case 0x2265: return 0117;
    case 0x2283: return 0122;
    case 0x23e8: return 0020;
    case 0x25c7: return 0127;
    case 0x2a7d: return 0116;
    case 0x2a7e: return 0117;
    default: return 0017;
    }
}

} // namespace

std::vector<std::uint8_t> encode_gost_text(std::string_view text)
{
    std::vector<std::uint8_t> encoded;
    encoded.reserve(text.size());

    for (std::size_t index = 0; index < text.size();) {
        const auto first = static_cast<unsigned char>(text[index]);
        std::uint32_t codepoint = first;
        std::size_t length = 1;
        std::uint32_t minimum = 0;
        if ((first & 0xe0) == 0xc0) {
            codepoint = first & 0x1f;
            length = 2;
            minimum = 0x80;
        } else if ((first & 0xf0) == 0xe0) {
            codepoint = first & 0x0f;
            length = 3;
            minimum = 0x800;
        } else if ((first & 0xf8) == 0xf0) {
            codepoint = first & 0x07;
            length = 4;
            minimum = 0x10000;
        } else if (first >= 0x80) {
            encoded.push_back(0017);
            ++index;
            continue;
        }

        bool valid = index + length <= text.size();
        for (std::size_t offset = 1; valid && offset < length; ++offset) {
            const auto continuation =
                static_cast<unsigned char>(text[index + offset]);
            if ((continuation & 0xc0) != 0x80) {
                valid = false;
                break;
            }
            codepoint = (codepoint << 6) | (continuation & 0x3f);
        }
        if (!valid || codepoint < minimum || codepoint > 0x10ffff
            || (codepoint >= 0xd800 && codepoint <= 0xdfff)) {
            encoded.push_back(0017);
            ++index;
            continue;
        }

        encoded.push_back(unicode_to_gost(codepoint));
        index += length;
    }
    return encoded;
}

namespace {

char gost_to_ascii(std::uint8_t byte)
{
    if (byte <= 0011) {
        return static_cast<char>('0' + byte);
    }

    static constexpr char latin[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
    static constexpr std::uint8_t latin_gost[] = {
        0040, 0042, 0061, 0077, 0045, 0100, 0101, 0055, 0102,
        0103, 0052, 0104, 0054, 0105, 0056, 0060, 0106, 0107,
        0110, 0062, 0111, 0112, 0113, 0065, 0063, 0114,
    };
    for (std::size_t index = 0; latin[index] != '\0'; ++index) {
        if (byte == latin_gost[index]) {
            return latin[index];
        }
    }

    switch (byte) {
    case 0012: return '+';
    case 0013: return '-';
    case 0014: return '/';
    case 0015: return ',';
    case 0016: return '.';
    case 0017: return ' ';
    case 0021: return '@';
    case 0022: return '(';
    case 0023: return ')';
    case 0025: return '=';
    case 0026: return ';';
    case 0027: return '[';
    case 0030: return ']';
    case 0031: return '*';
    case 0032: return '`';
    case 0033: return '\'';
    case 0034: return '#';
    case 0035: return '<';
    case 0036: return '>';
    case 0037: return ':';
    case 0115: return '^';
    case 0121: return '&';
    case 0123: return '~';
    case 0126: return '%';
    case 0130: return '|';
    case 0132: return '_';
    case 0133: return '!';
    case 0134: return '"';
    case 0136: return '?';
    default: return '?';
    }
}

std::uint32_t gost_to_unicode(std::uint8_t byte)
{
    static constexpr std::array<std::uint32_t, 0140> table = {{
        '0', '1', '2', '3', '4', '5', '6', '7',
        '8', '9', '+', '-', '/', ',', '.', ' ',
        0x23e8, 0x2191, '(', ')', 0x00d7, '=', ';', '[',
        ']', '*', 0x2018, 0x2019, 0x2260, '<', '>', ':',
        0x0410, 0x0411, 0x0412, 0x0413, 0x0414, 0x0415, 0x0416, 0x0417,
        0x0418, 0x0419, 0x041a, 0x041b, 0x041c, 0x041d, 0x041e, 0x041f,
        0x0420, 0x0421, 0x0422, 0x0423, 0x0424, 0x0425, 0x0426, 0x0427,
        0x0428, 0x0429, 0x042b, 0x042c, 0x042d, 0x042e, 0x042f, 'D',
        'F', 'G', 'I', 'J', 'L', 'N', 'Q', 'R',
        'S', 'U', 'V', 'W', 'Z', 0x203e, 0x2a7d, 0x2a7e,
        0x2228, 0x2227, 0x2283, 0x00ac, 0x00f7, 0x2261, '%', 0x25c7,
        '|', 0x2015, '_', '!', '"', 0x042a, 0x00b0, 0x2032,
    }};
    return byte < table.size() ? table[byte] : 0xfffd;
}

void write_utf8(std::ostream &output, std::uint32_t codepoint)
{
    if (codepoint <= 0x7f) {
        output.put(static_cast<char>(codepoint));
    } else if (codepoint <= 0x7ff) {
        output.put(static_cast<char>(0xc0 | (codepoint >> 6)));
        output.put(static_cast<char>(0x80 | (codepoint & 0x3f)));
    } else {
        output.put(static_cast<char>(0xe0 | (codepoint >> 12)));
        output.put(static_cast<char>(0x80 | ((codepoint >> 6) & 0x3f)));
        output.put(static_cast<char>(0x80 | (codepoint & 0x3f)));
    }
}

} // namespace

// Bootstrap character data at 21301; these are bytes, not instructions.
std::uint8_t native_external_character(std::uint8_t byte)
{
    static constexpr std::array<std::uint8_t, 256> table = {{
        0060, 0061, 0062, 0063, 0064, 0065, 0066, 0067, 0070, 0071, 0053, 0055, 0057, 0054, 0056, 0040,
        0000, 0100, 0050, 0051, 0000, 0075, 0073, 0133, 0135, 0052, 0042, 0047, 0030, 0074, 0076, 0072,
        0101, 0142, 0102, 0147, 0144, 0105, 0166, 0172, 0151, 0152, 0113, 0154, 0115, 0110, 0117, 0160,
        0120, 0103, 0124, 0131, 0146, 0130, 0143, 0176, 0173, 0175, 0171, 0170, 0174, 0140, 0161, 0104,
        0106, 0107, 0111, 0112, 0114, 0116, 0121, 0122, 0123, 0125, 0126, 0127, 0132, 0136, 0000, 0000,
        0000, 0046, 0000, 0000, 0000, 0000, 0045, 0044, 0000, 0000, 0137, 0041, 0042, 0000, 0000, 0047,
        0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000,
        0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0012, 0000, 0000, 0012, 0000, 0000,
        0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0012, 0000, 0000, 0000,
        0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000,
        0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000,
        0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000,
        0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000,
        0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000,
        0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000,
        0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0000, 0012,
    }};
    return table[byte];
}

// Bootstrap character data at 21354; these are bytes, not instructions.
static std::uint8_t external_gost_character(std::uint8_t byte)
{
    static constexpr std::array<std::uint8_t, 256> table = {{
        0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0377, 0136, 0136, 0136, 0136, 0136,
        0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0034, 0136, 0136, 0136, 0136, 0136, 0136, 0136,
        0017, 0133, 0134, 0136, 0127, 0126, 0121, 0033, 0022, 0023, 0031, 0012, 0015, 0013, 0016, 0014,
        0000, 0001, 0002, 0003, 0004, 0005, 0006, 0007, 0010, 0011, 0037, 0026, 0035, 0025, 0036, 0136,
        0021, 0040, 0042, 0061, 0077, 0045, 0100, 0101, 0055, 0102, 0103, 0052, 0104, 0054, 0105, 0056,
        0060, 0106, 0107, 0110, 0062, 0111, 0112, 0113, 0065, 0063, 0114, 0027, 0136, 0030, 0115, 0132,
        0075, 0136, 0041, 0066, 0044, 0136, 0064, 0043, 0136, 0050, 0051, 0136, 0053, 0136, 0136, 0136,
        0057, 0076, 0164, 0136, 0136, 0063, 0046, 0136, 0073, 0072, 0047, 0070, 0074, 0071, 0067, 0136,
        0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136,
        0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136,
        0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136,
        0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136,
        0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136,
        0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136,
        0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136,
        0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136, 0136,
    }};
    return table[byte];
}

std::string native_external_display(std::string_view external)
{
    std::ostringstream output;
    for (unsigned char byte : external)
        write_utf8(output, gost_to_unicode(external_gost_character(byte)));
    return output.str();
}

namespace {

void store_bytes(Machine &machine, std::uint16_t address,
                 const std::vector<std::uint8_t> &bytes,
                 std::size_t capacity)
{
    for (std::size_t word = 0; word < capacity / 6; ++word) {
        std::uint64_t packed = 0;
        for (std::size_t byte = 0; byte < 6; ++byte) {
            const std::size_t index = word * 6 + byte;
            packed <<= 8;
            if (index < bytes.size()) {
                packed |= bytes[index];
            }
        }
        machine.memory(static_cast<std::uint16_t>(address + word)) =
            Word48(packed);
    }
}

std::uint8_t load_byte(const Machine &machine, std::uint16_t address,
                       std::size_t index)
{
    const Word48 word = machine.memory(
        static_cast<std::uint16_t>(address + index / 6));
    const unsigned shift = static_cast<unsigned>(5 - index % 6) * 8;
    return static_cast<std::uint8_t>((word.raw() >> shift) & 0377);
}

void flush_console_output(Machine &machine, std::ostream &output,
                          bool unicode = false,
                          bool terminate_record = false)
{
    const auto &host_text = machine.console_host_text();
    std::size_t next_host_text = 0;
    const auto put_host_text = [&](std::size_t position) {
        while (next_host_text != host_text.size()
               && host_text[next_host_text].position <= position) {
            output << host_text[next_host_text++].text;
        }
    };
    const auto flush_range = [&](std::size_t begin, std::size_t end) {
        for (std::size_t index = begin; index < end; ++index) {
            put_host_text(index);
            const std::uint8_t byte = machine.console_output()[index];
            if (byte == gost_newline || byte == 0175) {
                output.put('\n');
            } else if (unicode) {
                write_utf8(output, gost_to_unicode(byte));
            } else {
                output.put(gost_to_ascii(byte));
            }
        }
    };

    std::size_t begin = 0;
    if (terminate_record) {
        for (const std::size_t end : machine.console_output_record_ends()) {
            flush_range(begin, end);
            output.put('\n');
            begin = end;
        }
    }
    flush_range(begin, machine.console_output().size());
    put_host_text(machine.console_output().size());
    machine.clear_console_output();
    output.flush();
}

void emit(Machine &machine, std::ostream &output,
          std::vector<std::uint8_t> bytes)
{
    if (bytes.size() >= output_capacity) {
        bytes.resize(output_capacity - 1);
    }
    bytes.push_back(gost_eof);
    store_bytes(machine, output_buffer, bytes, output_capacity);
    machine.emulate_e71(output_control);
    flush_console_output(machine, output);
}

} // namespace

int run_io_shell(Machine &machine, std::istream &input,
                 std::ostream &output)
{
    machine.reg(010) = 020170;
    machine.memory(input_control) = Word48(04034021041120221ULL);
    machine.memory(output_control) = Word48(04020025041120265ULL);

    std::string line;
    for (;;) {
        emit(machine, output, {0037});
        if (!std::getline(input, line)) {
            return 0;
        }
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }

        std::vector<std::uint8_t> encoded = encode_gost_text(line);
        if (encoded.size() >= input_capacity) {
            encoded.resize(input_capacity - 1);
        }
        machine.queue_console_input(std::move(encoded));
        machine.emulate_e71(input_control);

        std::vector<std::uint8_t> transferred;
        for (std::size_t index = 0; index < input_capacity; ++index) {
            const std::uint8_t byte = load_byte(machine, input_buffer, index);
            if (byte == gost_eof) {
                break;
            }
            transferred.push_back(byte);
        }
        if (transferred.size() == 1 && transferred.front() == gost_overline) {
            return 0;
        }
        transferred.push_back(gost_newline);
        emit(machine, output, std::move(transferred));
    }
}

int run_image_shell(Machine &machine, std::istream &input,
                    std::ostream &output,
                    std::uint64_t instruction_limit)
{
    machine.boot_static_image();
    const bool trace_cpu = std::getenv("POPLAN_CPU_TRACE") != nullptr;
    const bool trace_routines =
        std::getenv("POPLAN_ROUTINE_TRACE") != nullptr;
    if (std::getenv("POPLAN_INTERPRET_ONLY") != nullptr) {
        machine.set_translated_routines_enabled(false);
    }
    if (const char *disabled =
            std::getenv("POPLAN_DISABLE_TRANSLATED_ROUTINES")) {
        const char *cursor = disabled;
        while (*cursor != '\0') {
            char *end = nullptr;
            const unsigned long address = std::strtoul(cursor, &end, 8);
            if (end == cursor || address > 077777) {
                throw MachineError(
                    "invalid POPLAN_DISABLE_TRANSLATED_ROUTINES address");
            }
            machine.disable_translated_routine(
                static_cast<std::uint16_t>(address));
            cursor = end;
            if (*cursor == ',') {
                ++cursor;
            } else if (*cursor != '\0') {
                throw MachineError(
                    "invalid POPLAN_DISABLE_TRANSLATED_ROUTINES separator");
            }
        }
    }
    std::string line;
    while (machine.instruction_count() < instruction_limit) {
        if (trace_cpu) {
            std::clog << std::oct << std::setfill('0') << std::setw(5)
                      << machine.program_counter()
                      << (machine.right_half() ? 'R' : 'L')
                      << " acc=" << std::setw(16)
                      << machine.accumulator().raw()
                      << " r15=" << std::setw(5) << machine.reg(015)
                      << " word=" << std::setw(16)
                      << machine.memory(machine.program_counter()).raw()
                      << '\n';
        }
        const std::uint16_t entry = machine.program_counter();
        const std::uint64_t routine_count =
            machine.translated_routine_count();
        const ExecutionStatus status = machine.step();
        if (trace_routines
            && machine.translated_routine_count() != routine_count) {
            std::clog << "ROUTINE " << std::oct << std::setfill('0')
                      << std::setw(5) << entry << " -> "
                      << std::setw(5) << machine.program_counter() << '\n';
        }
        if (!machine.console_output().empty()
            || !machine.console_host_text().empty()
            || !machine.console_output_record_ends().empty()) {
            flush_console_output(machine, output, true, true);
        }
        if (status == ExecutionStatus::halted) {
            return 0;
        }
        if (status != ExecutionStatus::input_required) {
            continue;
        }

        if (trace_cpu) {
            std::clog << "INPUT_REQUIRED pc=" << std::oct
                      << machine.program_counter() << '\n';
        }

        output.put(':');
        output.flush();
        if (!std::getline(input, line)) {
            return 0;
        }
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }
        std::vector<std::uint8_t> encoded = encode_gost_text(line);
        machine.queue_console_input(std::move(encoded));
    }
    std::ostringstream message;
    message << "POPLAN instruction limit exceeded at " << std::oct
            << machine.program_counter();
    throw MachineError(message.str());
}

} // namespace poplan
