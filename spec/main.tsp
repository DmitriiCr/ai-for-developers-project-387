import "@typespec/http";
// Только ради `@multipleOf`: эмиттер JSON Schema не включён, openapi3 берёт декоратор отсюда.
import "@typespec/json-schema";

using Http;
using JsonSchema;

/**
 * Календарь звонков: владелец публикует типы встреч, гость записывается на слот.
 * Правила продукта — в docs/product-rules.md, doc-комментарии ссылаются на его разделы.
 */
@service(#{ title: "Call Booking API" })
@server("/", "Тот же хост, что и фронтенд")
namespace CallBooking;

/** Профиль владельца: имя и пояс. См. docs/product-rules.md, «Владелец и роли». */
model OwnerProfile {
  /** Имя владельца в именительном падеже, его показывает шапка гостя. */
  name: string;

  /** Пояс владельца, IANA-имя. См. docs/product-rules.md, «Время и часовой пояс». */
  timeZone: string;
}

/** Тип встречи, который создаёт владелец. См. docs/product-rules.md, «Типы встреч владельца». */
model EventType {
  /** Идентификатор типа встречи, его задаёт владелец. См. docs/product-rules.md, «Типы встреч владельца». */
  @minLength(1)
  @maxLength(64)
  @pattern("^[a-z0-9]+(-[a-z0-9]+)*$")
  id: string;

  /** Название, которое гость видит в Каталоге типов встреч; не из одних пробелов. См. docs/product-rules.md, «Типы встреч владельца». */
  @minLength(1)
  @maxLength(100)
  @pattern("\\S")
  title: string;

  /** Описание для гостя, может быть пустым. См. docs/product-rules.md, «Типы встреч владельца». */
  @maxLength(1000)
  description: string;

  /** Длительность в минутах. См. docs/product-rules.md, «Рабочие часы, шаг сетки и длительность». */
  @minValue(15)
  @maxValue(240)
  @multipleOf(15)
  durationMinutes: int32;
}

/** День окна записи для одного типа встречи. См. docs/product-rules.md, «Окно записи». */
model BookingWindowDay {
  /** Календарный день по поясу владельца. См. docs/product-rules.md, «Время и часовой пояс». */
  date: plainDate;

  /** Есть ли в этот день свободные старты для типа встречи. См. docs/product-rules.md, «Показ слотов». */
  hasFreeSlots: boolean;
}

/** Все дни окна записи по возрастанию. См. docs/product-rules.md, «Окно записи». */
@minItems(14)
@maxItems(14)
model BookingWindowDays is BookingWindowDay[];

/** Свободный старт дня для одного типа встречи. См. docs/product-rules.md, «Показ слотов». */
model Slot {
  /** Момент старта в UTC. См. docs/product-rules.md, «Время и часовой пояс». */
  start: utcDateTime;
}

/** Запрос гостя на бронирование слота. См. docs/product-rules.md, «Бронирование». */
model BookingRequest {
  /** Идентификатор типа встречи. См. docs/product-rules.md, «Типы встреч владельца». */
  eventTypeId: EventType.id;

  /** Момент старта с любым смещением. См. docs/product-rules.md, «Время и часовой пояс». */
  start: utcDateTime;

  /** Имя гостя; не из одних пробелов. См. docs/product-rules.md, «Бронирование». */
  @minLength(1)
  @maxLength(100)
  @pattern("\\S")
  guestName: string;

  /** Email гостя. См. docs/product-rules.md, «Бронирование». */
  @maxLength(254)
  @pattern("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")
  guestEmail: string;

  /** Тема разговора: необязательный текст гостя до 500 символов после обрезки краёв. См. docs/product-rules.md, «Бронирование». */
  @maxLength(500)
  topic?: string;
}

/** Бронирование слота гостем. См. docs/product-rules.md, «Бронирование». */
model Booking {
  /** Идентификатор бронирования, его создаёт сервер. См. docs/product-rules.md, «Бронирование». */
  @format("uuid")
  id: string;

  /** Идентификатор типа встречи. См. docs/product-rules.md, «Типы встреч владельца». */
  eventTypeId: EventType.id;

  /** Момент старта в UTC. См. docs/product-rules.md, «Время и часовой пояс». */
  start: utcDateTime;

  /** Момент конца в UTC: старт плюс длительность типа встречи. См. docs/product-rules.md, «Бронирование». */
  end: utcDateTime;

  /** Имя гостя, как он его ввёл. См. docs/product-rules.md, «Бронирование». */
  guestName: BookingRequest.guestName;

  /** Email гостя, как он его ввёл. См. docs/product-rules.md, «Бронирование». */
  guestEmail: BookingRequest.guestEmail;

  /** Тема разговора, уже обрезанная по краям; незаполненная тема в ответе отсутствует. См. docs/product-rules.md, «Бронирование». */
  @maxLength(500)
  topic?: string;
}

/** Код ошибки API. Статус и условия каждого кода — в docs/product-rules.md, «Ошибки API». */
enum ErrorCode {
  validation_error,
  event_type_not_found,
  outside_booking_window,
  start_in_past,
  start_off_grid,
  outside_working_hours,
  slot_taken,
  event_type_id_taken,
  not_found,
  method_not_allowed,
  internal_error,
}

/** Нарушение схемы в одном поле запроса. См. docs/product-rules.md, «Ошибки API». */
model FieldError {
  /** Имя поля или параметра запроса. */
  field: string;

  /** Текст для разработчика. */
  message: string;
}

/** Тело любой ошибки API. См. docs/product-rules.md, «Ошибки API». */
@error
model ApiError {
  /** Код ошибки, по нему интерфейс выбирает текст. */
  code: ErrorCode;

  /** Текст для разработчика, интерфейс его не показывает. */
  message: string;

  /** Нарушения схемы, только у `validation_error`. */
  fields?: FieldError[];
}

@route("/api/profile")
@tag("guest")
interface Profile {
  /** Профиль владельца, только чтение. См. docs/product-rules.md, «Владелец и роли». */
  @get get(): OwnerProfile | ApiError;
}

@route("/api/event-types")
@tag("guest")
interface EventTypes {
  /** Типы встреч владельца в порядке создания. См. docs/product-rules.md, «Каталог типов встреч». */
  @get list(): EventType[] | ApiError;

  /**
   * Тип встречи по идентификатору для Страницы типа встречи: 404 `not_found`, 422 `validation_error`. См. docs/product-rules.md, «Страница типа встречи».
   * @param eventTypeId Идентификатор типа встречи. См. docs/product-rules.md, «Типы встреч владельца».
   */
  @get get(@path eventTypeId: EventType.id):
    | EventType
    | NotFoundError
    | UnprocessableError
    | ApiError;

  /**
   * Дни окна записи по возрастанию для календаря Страницы типа встречи: 404 `not_found`, 422 `validation_error`. См. docs/product-rules.md, «Окно записи».
   * @param eventTypeId Идентификатор типа встречи. См. docs/product-rules.md, «Типы встреч владельца».
   */
  @get
  @route("{eventTypeId}/days")
  listDays(@path eventTypeId: EventType.id):
    | BookingWindowDays
    | NotFoundError
    | UnprocessableError
    | ApiError;

  /**
   * Свободные старты дня по возрастанию: 404 `not_found`; 422 `validation_error`, `outside_booking_window`. См. docs/product-rules.md, «Показ слотов».
   * @param eventTypeId Идентификатор типа встречи. См. docs/product-rules.md, «Типы встреч владельца».
   * @param date Календарный день по поясу владельца. См. docs/product-rules.md, «Время и часовой пояс».
   */
  @get
  @route("{eventTypeId}/slots")
  listSlots(@path eventTypeId: EventType.id, @query date: plainDate):
    | Slot[]
    | NotFoundError
    | UnprocessableError
    | ApiError;
}

@route("/api/bookings")
@tag("guest")
interface Bookings {
  /**
   * Забронировать слот: 422 `validation_error`, `event_type_not_found`, `outside_booking_window`, `start_in_past`, `start_off_grid`, `outside_working_hours`; 409 `slot_taken` — слот пересекается с бронированием любого типа встречи. См. docs/product-rules.md, «Бронирование», «Показ слотов».
   * @param booking Тип встречи, старт, имя, email и, необязательно, тема разговора гостя.
   */
  @post create(@body booking: BookingRequest):
    | Created<Booking>
    | ConflictError
    | UnprocessableError
    | ApiError;
}

/** Ответ 201: ресурс создан, в теле — он сам. */
model Created<T> {
  @statusCode _: 201;
  @body body: T;
}

/** Ошибка 404: сущности с идентификатором из пути нет. См. docs/product-rules.md, «Ошибки API». */
@error
model NotFoundError {
  @statusCode _: 404;
  @body body: ApiError;
}

/** Ошибка 409: запрос противоречит уже сохранённым данным. См. docs/product-rules.md, «Ошибки API». */
@error
model ConflictError {
  @statusCode _: 409;
  @body body: ApiError;
}

/** Ошибка 422: данные не проходят схему или правило продукта. См. docs/product-rules.md, «Ошибки API». */
@error
model UnprocessableError {
  @statusCode _: 422;
  @body body: ApiError;
}

/** Операции владельца. См. docs/product-rules.md, «Владелец и роли». */
@route("/api/owner")
@tag("owner")
namespace Owner {
  @route("/event-types")
  interface OwnerEventTypes {
    /**
     * Создать тип встречи: 409 `event_type_id_taken`, 422 `validation_error`. См. docs/product-rules.md, «Типы встреч владельца».
     * @param eventType Новый тип встречи, его идентификатор задаёт владелец.
     */
    @post create(@body eventType: EventType):
      | Created<EventType>
      | ConflictError
      | UnprocessableError
      | ApiError;
  }

  @route("/bookings")
  interface OwnerBookings {
    /** Предстоящие встречи всех типов встреч по возрастанию старта. См. docs/product-rules.md, «Предстоящие встречи». */
    @get list(): Booking[] | ApiError;
  }
}
