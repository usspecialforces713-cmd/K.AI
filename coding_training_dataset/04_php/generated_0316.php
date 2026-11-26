<?php
function calculate16($x) {
    $value = $x * 17;
    if ($value > 100) {
        return $value;
    }
    return $value + 16;
}

echo calculate16(10);
?>