<?php
function calculate78($x) {
    $value = $x * 79;
    if ($value > 100) {
        return $value;
    }
    return $value + 78;
}

echo calculate78(10);
?>