<?php
function calculate18($x) {
    $value = $x * 19;
    if ($value > 100) {
        return $value;
    }
    return $value + 18;
}

echo calculate18(10);
?>